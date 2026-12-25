"""Reply to a question about the software itself when no user guide answers it (trace 25/12: "Em có xóa được Sản phẩm
trong kho không" was told a legal basis was missing). The model answers what was asked from the list of pages below; one
fixed sentence fits only one kind of question. What the asker's role may do is worked out here, not by the model: the
first real run sent an accountant to delete a product on a page they can only read."""

import re

from pydantic import BaseModel, ConfigDict, Field

from app.modules.tax_qa.application.ports import TaxQADeps
from app.modules.tax_qa.domain.memory import address_instruction
from app.modules.tax_qa.workflows.agent_tools import ACTION_TOOLS
from app.modules.tax_qa.workflows.nodes.common import NO_GUIDE_ANSWER, format_history, response
from app.modules.tax_qa.workflows.state import TaxQAState
from app.prompts.registry import render_prompt
from app.shared.errors import LLMError
from app.shared.tracing import TraceContext

PROMPT = ("software_help", "v1")
CITATION_LABEL = re.compile(r"\s*\[[CW]\d+\]", re.IGNORECASE)
PROPOSALS = {
    "propose_product_tax": "đổi loại thuế GTGT của một sản phẩm (người dùng chọn sản phẩm bằng nút Thêm sản phẩm trong "
                           "khung chat rồi hỏi mức thuế)",
    "propose_tax_profile": "cập nhật hồ sơ thuế doanh nghiệp",
}
ROLE_NAMES = {
    "OWNER": "chủ doanh nghiệp", "ADMIN": "quản trị viên", "ACCOUNTANT": "kế toán", "SALES_STAFF": "nhân viên bán hàng",
    "WAREHOUSE_STAFF": "nhân viên kho", "HR_STAFF": "nhân sự", "TAX_REVIEWER": "người duyệt kho luật",
}
SALES, STOCK, BOOKS = ("SALES_STAFF", "OWNER"), ("WAREHOUSE_STAFF", "OWNER"), ("ACCOUNTANT", "OWNER")
STOCK_READ = ("WAREHOUSE_STAFF", "ACCOUNTANT", "OWNER")
# (page as the menu names it, who may do it, what can be done there); None = everyone. The first line of a page is who
# may open it. From frontend menu.constant.ts and the pages; a test keeps the names and the roles in step with the menu.
FEATURES: list[tuple[str, tuple[str, ...] | None, str]] = [
    ("Trang chủ", None, "lối tắt tới các trang"),
    ("Trang chủ", ("OWNER",), "xem doanh thu, lợi nhuận, chi phí nhân sự, công nợ, hàng sắp hết"),
    ("Trợ lý thuế", None, "hỏi đáp thuế, kế toán; đính kèm file để hỏi"),
    ("Kho luật", None, "tra cứu văn bản pháp luật"),
    ("Kho luật", ("TAX_REVIEWER", "OWNER"), "tải văn bản lên, duyệt, ngừng dùng văn bản"),
    ("Hóa đơn bán hàng", SALES, "bán tại quầy, quét mã vạch, thu tiền mặt hoặc chuyển khoản QR, xem lại và in hóa đơn, "
                                "trả hàng, lập hóa đơn điều chỉnh giảm, hủy hóa đơn đang chờ chuyển khoản"),
    ("Khách hàng", SALES, "thêm, sửa, xóa khách hàng; xem lịch sử mua"),
    ("Sản phẩm", STOCK_READ, "xem danh sách sản phẩm"),
    ("Sản phẩm", STOCK, "thêm, sửa, xóa sản phẩm và nhóm hàng (sản phẩm còn tồn kho thì chưa xóa được); đổi mức thuế "
                        "của sản phẩm khi sửa sản phẩm; nhập sản phẩm từ file"),
    ("Phiếu nhập hàng", STOCK_READ, "xem phiếu nhập hàng"),
    ("Phiếu nhập hàng", STOCK, "lập phiếu nhập, sửa phiếu nháp"),
    ("Kiểm kê kho", STOCK, "tạo phiếu kiểm kê, nhập số đếm thực tế, duyệt để điều chỉnh tồn, xóa phiếu nháp"),
    ("Nhà cung cấp", STOCK_READ, "xem nhà cung cấp và lịch sử nhập hàng"),
    ("Nhà cung cấp", STOCK, "thêm, sửa nhà cung cấp"),
    ("Nhà cung cấp", BOOKS, "xem công nợ phải trả, lập phiếu chi"),
    ("Đối soát ngân hàng", BOOKS, "xem tiền về, gán giao dịch với hóa đơn, xử lý giao dịch cần hoàn tiền"),
    ("Mức thuế VAT", STOCK_READ, "xem các mức thuế"),
    ("Mức thuế VAT", BOOKS, "thêm, sửa, xóa mức thuế; gán mức thuế cho sản phẩm"),
    ("Cảnh báo thuế", BOOKS, "quét sản phẩm gắn sai thuế suất, xác nhận, chọn mức khác hoặc bỏ qua cảnh báo"),
    ("Quy tắc lương", BOOKS, "quy tắc lương, bảo hiểm, biểu thuế thu nhập cá nhân"),
    ("Bảng lương", BOOKS, "xem và tính lương, sửa phụ cấp, thưởng, khấu trừ, duyệt bảng lương"),
    ("Nhân viên", ("HR_STAFF", "OWNER"), "thêm, sửa, xóa hồ sơ nhân viên, tạo tài khoản đăng nhập cho nhân viên"),
    ("Chấm công", BOOKS, "bảng công theo tháng, ngày lễ, nghỉ hằng tuần, nhập công từ Excel/CSV"),
    ("Nghỉ phép", None, "tạo và theo dõi đơn nghỉ phép"),
    ("Doanh nghiệp", ("ADMIN", "OWNER"), "thông tin doanh nghiệp, hồ sơ thuế, tài khoản nhận chuyển khoản"),
    ("Tài khoản", ("ADMIN", "OWNER", "HR_STAFF"), "tạo tài khoản, gán vai trò, khóa tài khoản"),
    ("Menu tài khoản trên thanh đầu trang", None, "đổi mật khẩu"),
]


def _names(roles: tuple[str, ...]) -> str:
    return ", ".join(ROLE_NAMES[role] for role in roles)


def feature_lines(asker: list[str]) -> str:
    """What the software can do, already split by what this asker may do; with no known role, who may do each."""
    def line(page: str, roles: tuple[str, ...] | None, what: str, who: bool) -> str:
        return f"- {page}: {what}" + (f" (dành cho: {_names(roles)})" if who and roles else "")

    if not asker:
        return "\n".join(line(*feature, True) for feature in FEATURES)
    may = [f for f in FEATURES if f[1] is None or set(f[1]) & set(asker)]
    rest = [f for f in FEATURES if f not in may]
    text = "NGƯỜI HỎI LÀM ĐƯỢC:\n" + "\n".join(line(*feature, False) for feature in may)
    if rest:
        text += "\n\nNGƯỜI HỎI KHÔNG CÓ QUYỀN LÀM:\n" + "\n".join(line(*feature, True) for feature in rest)
    return text


class SoftwareReply(BaseModel):
    model_config = ConfigDict(extra="forbid")
    assistant_asked_to_act: bool = Field(
        description="true khi câu mới hỏi hoặc nhờ CHÍNH TRỢ LÝ làm (em có … được không, … giúp anh); hỏi cách làm, "
                    "hỏi chỗ xem hay hỏi phần mềm có gì thì false")
    matched_feature: str = Field(
        max_length=300, description="Dòng CHỨC NĂNG khớp với điều được hỏi; không có thì để rỗng")
    answer: str = Field(min_length=1, max_length=1500)


def asks_about_software(state: TaxQAState) -> bool:
    return state.get("source_type") == "user_guide" or state.get("intent") == "system_action"


def proposals_line(tools: list[str]) -> str:
    offered = [PROPOSALS[name] for name in ACTION_TOOLS if name in tools]
    if not offered:
        return "Chưa tạo được đề xuất thay đổi dữ liệu nào."
    return ("Tạo được đề xuất " + " và ".join(offered) + "; dữ liệu chỉ đổi khi người có quyền bấm Xác nhận.")


async def software_reply(deps: TaxQADeps, trace: TraceContext | None, state: TaxQAState) -> dict:
    """The response is "answered": "insufficient_evidence" makes the page add that the legal basis is short and
    leaves the request owed to the next turn."""
    name, version = PROMPT
    settings = deps.settings
    system, user = render_prompt(
        name, version,
        proposals=proposals_line(settings.tax_qa_agent_tools if settings.tax_qa_agent_answer_enabled else []),
        address=address_instruction((state.get("user_memory") or {}).get("address")),
        features=feature_lines(state.get("user_roles") or []),
        history=format_history(state.get("history", []), settings.history_max_turns),
        question=state["question"],
    )
    try:
        reply: SoftwareReply = await deps.gateway.structured_completion(
            "software_help", system, user, SoftwareReply, trace=trace, node_name="software_help",
            prompt_version=version)
        answer = CITATION_LABEL.sub("", reply.answer).strip()
    except LLMError:
        answer = ""
    return {"needs_expert": False, "clarification": None,
            "response": response(state, answer=answer or NO_GUIDE_ANSWER, confidence=1.0 if answer else 0.3)}
