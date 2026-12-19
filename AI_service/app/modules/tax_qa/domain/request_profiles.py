"""Presentation and review criteria shared across taxes; never legal rules.

Types are selected by the existing query-understanding call. They do not select
tax rates, change retrieval filters or make evidence sufficient by themselves.
"""

from dataclasses import dataclass
from typing import Literal

RequestType = Literal["rate", "procedure", "calculation", "eligibility", "general"]
PROFILE_VERSION = "request_profiles.v4"
RequestedOutputKind = Literal[
    "rate_or_threshold", "monetary_amount", "formula", "steps", "documents", "deadline", "eligibility", "explanation",
    "document_effectivity",
]
OUTPUT_TYPES: dict[RequestedOutputKind, RequestType] = {
    "rate_or_threshold": "rate",
    "monetary_amount": "calculation",
    "formula": "calculation",
    "steps": "procedure",
    "documents": "procedure",
    "deadline": "procedure",
    "eligibility": "eligibility",
    "explanation": "general",
    "document_effectivity": "general",
}


@dataclass(frozen=True)
class RequestProfile:
    title: str
    instructions: str
    review_criteria: tuple[str, ...]


PROFILES = {
    "rate": RequestProfile(
        "Mức, ngưỡng và thuế suất",
        "Mở đầu bằng mức áp dụng gắn với dữ kiện người dùng và điều kiện quyết định nếu còn chưa rõ. "
        "Giải thích ngắn cách đối chiếu dữ kiện với ngưỡng và kỳ xét theo nguồn; không lặp lại kết luận "
        "bằng một câu chép lại cùng ngưỡng. Chỉ giải thích các thành phần của chỉ tiêu khi được hỏi hoặc "
        "khi chúng làm thay đổi kết luận. Với thuế TNDN theo doanh thu, nếu có căn cứ, giải thích dễ hiểu "
        "doanh thu dùng chọn mức khác thu nhập dùng tính tiền thuế; chép câu 'căn cứ tính thuế là...' "
        "đơn thuần chưa giải thích sự khác biệt. Không đòi chi phí/lợi nhuận để trả lời câu chỉ hỏi mức.",
        (
            "Mức áp dụng có gắn với dữ kiện cụ thể và điều kiện, thay vì chỉ chép bảng mức không?",
            "Lý do có đối chiếu đúng ngưỡng, đơn vị và kỳ xét theo nguồn không?",
            "Nếu cần phân biệt chỉ tiêu xét mức với căn cứ tính tiền, người đọc có hiểu được sự khác biệt không?",
        ),
    ),
    "procedure": RequestProfile(
        "Thủ tục, hồ sơ và thời hạn",
        "Trình bày những việc người dùng thực sự hỏi theo thứ tự thực hiện hoặc danh sách rõ ràng. "
        "Nêu giấy tờ, nơi nộp, thời hạn hoặc biểu mẫu khi được hỏi hoặc cần để thực hiện việc đó, và có "
        "nguồn trực tiếp. Câu chỉ hỏi hồ sơ không cần kéo thêm mọi thủ tục khác. Mỗi mục được gọi là "
        "bắt buộc cần căn cứ riêng; không suy danh sách giấy tờ từ một công thức hay thông lệ. "
        "Nguồn thiếu một phần thì chỉ rõ phần thiếu, giữ các bước đã có căn cứ.",
        (
            "Các bước/giấy tờ/nơi nộp/thời hạn được hỏi đã được trả lời hoặc nêu rõ giới hạn nguồn chưa?",
            "Từng thành phần được gọi là bắt buộc có được nguồn trực tiếp hỗ trợ không?",
            "Người dùng có biết việc cần làm tiếp theo, với đúng đối tượng và phạm vi đang hỏi không?",
        ),
    ),
    "calculation": RequestProfile(
        "Công thức và tính số tiền",
        "Nêu công thức có căn cứ, giải thích các biến và tách dữ kiện đã biết khỏi dữ kiện còn thiếu. "
        "Chỉ thay số được người dùng xác nhận và quy định có nguồn, giữ đúng đơn vị/kỳ tính. "
        "Không suy thu nhập tính thuế, chi phí hay lợi nhuận từ doanh thu. Nếu thiếu dữ kiện, vẫn nêu "
        "phương pháp có nguồn và dữ kiện cần bổ sung; chỉ hỏi lại theo cơ chế missing_field khi thực sự "
        "chưa thể trả lời hữu ích. Không tự đặt một khoản thuế, ưu đãi hay công thức để đủ nội dung.",
        (
            "Công thức và các biến có đủ căn cứ và được giải thích không?",
            "Phép tính có dùng đúng dữ kiện đã xác nhận, đơn vị và kỳ không?",
            "Dữ kiện thiếu có được nêu cụ thể, tránh tạo ra một số tiền giả định không?",
        ),
    ),
    "eligibility": RequestProfile(
        "Có được, có phải và điều kiện áp dụng",
        "Trả lời có/không hoặc các nhánh có điều kiện ngay từ đầu theo dữ kiện đã xác nhận. "
        "Nêu căn cứ quyết định và ngoại lệ liên quan sát kết luận. Thiếu điều kiện thì không chọn "
        "nhánh rồi che bằng caveats; hỏi đúng dữ kiện hoặc trình bày rõ các nhánh. Phân biệt thiếu "
        "nguồn với thiếu dữ kiện người dùng; không suy được miễn nghĩa vụ từ việc nguồn chưa nêu.",
        (
            "Kết luận có/không hoặc các nhánh có điều kiện có trả lời đúng tình huống người dùng không?",
            "Điều kiện quyết định và ngoại lệ có nằm cạnh kết luận, không bị đẩy hết sang caveats không?",
            "Câu hỏi bổ sung, nếu có, có thực sự làm đổi kết luận và chưa được người dùng trả lời không?",
        ),
    ),
    "general": RequestProfile(
        "Giải thích hoặc yêu cầu chưa rõ loại",
        "Bám câu hỏi gốc và lịch sử liên quan để giải thích khái niệm, nguyên tắc hoặc so sánh có nguồn. "
        "Chọn độ dài đủ giải quyết yêu cầu. Khi phân loại chưa chắc, vẫn trả lời phần có căn cứ; "
        "không yêu cầu người dùng chọn loại câu hỏi hoặc tự thêm một danh sách nghĩa vụ.",
        ("Phần giải thích có giải quyết đúng câu hỏi và giữ đúng phạm vi nguồn không?",),
    ),
}

SHARED_INSTRUCTIONS = (
    "Đây là hướng dẫn tổ chức nội dung, không phải căn cứ pháp luật hoặc bằng chứng đã đủ dữ kiện. "
    "Câu hỏi gốc và lịch sử đã xác nhận quyết định yêu cầu; nhãn phân loại chỉ hỗ trợ. "
    "Viết một answer liền mạch; mỗi nhận định có nguồn ngay cạnh. Mở đầu trả lời trực tiếp tình huống, "
    "đưa điều kiện làm đổi kết luận ngay cạnh kết luận. Giải thích lý do bằng lời dễ hiểu, tránh lặp ý. "
    "Với yêu cầu nhiều loại, ghép các ý liên quan một lần, theo thứ tự người dùng hỏi; không tạo "
    "một câu trả lời hoàn chỉnh lặp lại cho từng loại. Dùng Markdown gọn khi giúp đọc: đoạn ngắn, "
    "danh sách cho bước/giấy tờ; không ép mọi câu thành nhiều tiêu đề. Quote nguyên văn nằm trong "
    "citations, không tự chèn nguyên đoạn luật vào answer; chỉ trích trong answer khi người dùng "
    "cần nguyên văn hoặc không thể giải thích ngắn mà giữ nghĩa. Giữ phạm vi phủ định, ngoặc và "
    "từng thành phần danh sách; không mở rộng 'không bao gồm' sang các mục ngoài ngoặc. "
    "Mọi số liệu, điều kiện, công thức và nghĩa vụ phải có căn cứ. Chỉ bổ sung phần người dùng cần "
    "và nguồn hỗ trợ; thiếu nguồn một phần thì nêu giới hạn, không bịa để điền đủ tiêu chí."
)

SHARED_REVIEW_CRITERIA = (
    "Trả lời trực tiếp yêu cầu thực tế, có dùng dữ kiện đã xác nhận không?",
    "Các nhận định, phép tính và điều kiện có được nguồn đúng đối tượng/ngày hỗ trợ không?",
    "Nội dung có dễ hiểu, không lặp ý và không chép luật dài ngoài yêu cầu không?",
)


def asks_no_amount(state: dict) -> bool:
    """The rewrite classified every request of the turn and none is an amount to compute: a deadline, a level the law
    sets, a condition. The calculators that go by the words of the question then leave it to the law search: live
    17/12 "khoản lỗ … được trừ vào những năm nào" was rewritten with "khi tính thuế TNDN" and asked for revenue."""
    units = state.get("request_units", [])
    kinds = [set(u.get("requested_kinds") or []) for u in units]
    return bool(kinds) and all(kinds) and not set().union(*kinds) & {"monetary_amount", "formula"}


def normalize_request_types(values: list[str] | None) -> list[RequestType]:
    selected = list(dict.fromkeys(value for value in (values or []) if value in PROFILES))
    return selected or ["general"]


def select_request_outputs(outputs: list[dict], user_request: str) -> dict:
    """Bind model-selected goals to user wording, then derive presentation types.

    This checks provenance, not whether a model's semantic choice is correct.
    No keyword rule guesses a tax rate or rewrites a goal from the user's numbers.
    """
    selected, rejected = [], []
    normalized_request = " ".join(user_request.casefold().split())
    for output in outputs:
        kind = output.get("kind")
        evidence = " ".join(output.get("evidence", "").casefold().split())
        if kind not in OUTPUT_TYPES or not evidence or evidence not in normalized_request:
            rejected.append({**output, "reason": "not_grounded_in_current_user_request"})
        elif output not in selected:
            selected.append(output)
    return {
        "request_types": normalize_request_types([OUTPUT_TYPES[item["kind"]] for item in selected]),
        "requested_outputs": selected,
        "rejected_outputs": rejected,
    }


def select_referenced_outputs(outputs: list[dict], sources: list[dict]) -> dict:
    """Resolve user-text references without accepting or fuzzy-matching a model quote.

    Source identity is verified; kind still needs semantic evaluation with a model.
    """
    by_id = {s["source_id"]: s.get("parent_text", s["text"]) for s in sources}
    selected, rejected = [], []
    for output in outputs:
        source_id = output.get("source_id")
        if output.get("kind") not in OUTPUT_TYPES or type(source_id) is not int or source_id not in by_id:
            rejected.append({**output, "reason": "unknown_request_source"})
        else:
            resolved = {**output, "evidence": by_id[source_id]}
            if resolved not in selected:
                selected.append(resolved)
    status = (
        "partial"
        if selected and rejected
        else ("invalid_reference" if rejected else ("resolved" if selected else "uncertain"))
    )
    return {
        "request_types": normalize_request_types([OUTPUT_TYPES[item["kind"]] for item in selected]),
        "requested_outputs": selected,
        "rejected_outputs": rejected,
        "classification_status": status,
    }


def request_contract(values: list[str] | None) -> str:
    types = normalize_request_types(values)
    return "\n\n".join(
        [
            SHARED_INSTRUCTIONS,
            *(f"{PROFILES[k].title} ({k}): {PROFILES[k].instructions}" for k in types),
        ]
    )


def review_criteria(values: list[str] | None) -> list[str]:
    return list(
        dict.fromkeys(
            [
                *SHARED_REVIEW_CRITERIA,
                *(item for k in normalize_request_types(values) for item in PROFILES[k].review_criteria),
            ]
        )
    )
