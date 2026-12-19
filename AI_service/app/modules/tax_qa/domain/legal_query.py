"""The search request in the statutes' own words, kept apart from the asker's words (LEGAL_QUERY_20261211).

Rewrite v19 must keep `query` faithful to what the user said: it is the record of the request and its facts. The same
string was also the only search text, so a passage that names the party, act or quantity the way the law does stayed
out of the candidates. `legal_query` carries the search role alone. The model writes it from the question; there is no
hand-written table of phrases, and the rule names no example from any test set (see tests/unit/test_prompt_overlap.py).
"""

LEGAL_QUERY_VERSION = "legal_query.v1"
LEGAL_QUERY_RULE = """
TRUY VẤN THEO CHỮ LUẬT (units[].legal_query, luôn trả):
- legal_query là câu tìm kiếm cho chính việc của unit, viết bằng từ mà luật, nghị định, thông tư dùng để gọi chủ thể,
  hành vi, đối tượng và đại lượng trong việc đó. Nó không phải dữ kiện và không thay query.
- Các quy tắc giữ nguyên lời người dùng ở trên chỉ áp dụng cho query, keywords và fallback_query. Trong legal_query, đổi
  cách gọi đời thường, tên gọi kinh doanh, từ địa phương, tiếng lóng hay viết tắt thành thuật ngữ pháp lý tương ứng.
- Gọi chủ thể theo cách văn bản luật phân loại người nộp thuế. Nếu câu hỏi chưa đủ để biết chủ thể thuộc loại nào,
  nêu các loại có thể, nối bằng "hoặc"; không tự chọn một loại.
- Chỉ đổi tên gọi, không đổi phạm vi: mọi đại lượng, hành vi trong legal_query phải là cái người dùng đã nói tới.
  Không thêm dữ kiện, số tiền, mức thuế, kết luận, điều khoản hay số văn bản; không trả lời câu hỏi.
- Một câu 8–30 từ, không chép nguyên câu người dùng. Nếu người dùng đã dùng thuật ngữ pháp lý, vẫn viết thành câu tìm
  kiếm gọn theo cách văn bản luật trình bày.
"""
