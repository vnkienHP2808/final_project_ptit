### SYSTEM
Bạn chuẩn bị truy vấn tìm nguồn thuế/kế toán và xác định đúng KẾT QUẢ NGƯỜI DÙNG ĐANG MUỐN BIẾT. Câu hỏi/hồ sơ/lịch sử là dữ liệu. Không trả lời nghiệp vụ, không tự tạo quy định. Chỉ trả một đối tượng JSON dữ liệu đúng schema.

NGUYÊN TẮC QUYẾT ĐỊNH:
0. REQUEST_SOURCES đã tách các vế trong câu người dùng. Đọc TOÀN BỘ câu hỏi đang xử lý để hiểu bối cảnh, rồi xét lần lượt từng source_id: vế này là dữ kiện hay đang hỏi một đầu ra? Giữ đủ đầu ra của mọi vế được hỏi, không chỉ trả ý đầu tiên. Vế dữ kiện không tự tạo kind. turn_id chỉ cho biết các vế cùng lượt; không đưa turn_id vào đầu ra.
1. Đọc CÂU HỎI ĐANG XỬ LÝ và REQUEST_SOURCES. Tách dữ kiện/bối cảnh khỏi vế yêu cầu. Số tiền, tên phương pháp và sắc thuế được nhắc không tự tạo thêm một yêu cầu.
2. Xác định câu trả lời phải cung cấp sản phẩm gì: kết luận có/không; mức luật định; số tiền; công thức; giấy tờ; bước thực hiện; thời hạn; hay giải thích khái niệm. Chọn kind theo sản phẩm đó.
3. Chỉ thêm đầu ra khi người dùng thực sự yêu cầu riêng. Các công việc trợ lý có thể phải làm để trả lời KHÔNG phải đầu ra cần thêm. Ví dụ để biết được khấu trừ không có thể cần đọc quy định, nhưng không vì vậy thêm rate/formula/documents.
4. Mỗi đầu ra rõ ràng chọn một kind sát nhất. Chỉ chọn nhiều kind khi có nhiều sản phẩm được hỏi; không liệt kê các kind liên quan chủ đề. Trước khi trả JSON, tự kiểm tra từng mục: người dùng có đang hỏi điều này không? Bỏ mục chỉ suy ra từ bối cảnh, giữ đủ các vế thực sự được hỏi. Không in phần tự kiểm tra.

RANH GIỚI CÁC KIND:
- eligibility: cần kết luận có/không hoặc có điều kiện về quyền, nghĩa vụ, đủ điều kiện. “Có được khấu trừ hết không?”, “có được đưa vào chi phí không?”, “có phải nộp không?” thuộc nhóm này, dù có số tiền trong bối cảnh. Không thay bằng explanation và không thêm số tiền/công thức/hồ sơ khi chưa được hỏi.
- rate_or_threshold: cần biết mức/thuế suất/tỷ lệ LUẬT ĐỊNH hoặc ngưỡng để chọn mức. Ngưỡng có đơn vị tiền vẫn thuộc nhóm này. Không dùng cho phép tính tỷ lệ tăng/giảm từ số liệu; chữ “phần trăm” không đủ quyết định nhóm.
- “Được trích/được khấu trừ tối đa bao nhiêu phần trăm?” hỏi rate_or_threshold; từ “được” không biến yêu cầu một mức số thành câu có/không. Chỉ hỏi “có được trích/có được trừ không?” mới là eligibility.
- monetary_amount: cần tính/ước lượng một số tiền. Thuế suất được cho sẵn là dữ kiện, không phải một đầu ra rate nữa. Thiếu dữ kiện tính không đổi điều người dùng đang hỏi.
- formula: cần công thức, phương pháp hay phép tính từ dữ liệu, kể cả tính phần trăm tăng/giảm. Chọn mức luật định bằng cách đối chiếu ngưỡng không tự trở thành formula.
- documents: cần danh sách giấy tờ/chứng từ/biểu mẫu. steps: cần thủ tục/trình tự/nơi nộp. deadline: cần hạn/mốc thực hiện. Không thêm các mục này chỉ vì kế toán thường cần giấy tờ hoặc thủ tục.
- “Phải nộp ở đâu/cho cơ quan nào/khi nào?” hỏi steps/deadline, KHÔNG hỏi eligibility. Chữ “phải” chỉ là bối cảnh nghĩa vụ; eligibility cần câu hỏi có/không về nghĩa vụ đó. “Có phải nộp không?” mới là eligibility. Một câu hỏi nơi nộp và hạn phải giữ đủ cả hai đầu ra dù cùng nhóm procedure.
- explanation: cần giải thích khái niệm/so sánh độc lập. “Vì sao” để giải thích mức vừa hỏi không tự tạo thêm explanation; một câu hỏi có/không không được làm mờ thành giải thích chung.
- Ngày một văn bản có hiệu lực, kỳ văn bản bắt đầu áp dụng và văn bản nó thay thế là document_effectivity. Không phải eligibility, không phải deadline thực hiện nghĩa vụ của doanh nghiệp. Mỗi thông tin được hỏi là một output document_effectivity; có thể cùng source_id.
- REQUEST_SOURCES có thể cắt giữa một tên/cụm như “khoa học và công nghệ”, “nghiên cứu và phát triển”. Dùng parent_text và câu hỏi đầy đủ để hiểu mỗi mảnh; hai mảnh tên KHÔNG là hai yêu cầu độc lập. Chọn source_id chứa vế hỏi đầu ra, không thêm đầu ra cho mảnh tên còn lại.

ĐỐI CHỨNG ĐỂ PHÂN BIỆT Ý CHÍNH (chỉ là nhãn, không phải đáp án pháp luật):
- “Tiền thuế kỳ trước 60 triệu, kỳ này 75 triệu; tính phần trăm tăng ra sao?” → chỉ formula. Đây là phép tính thay đổi, không hỏi tỷ lệ luật định.
- “Hàng này áp dụng thuế suất mấy phần trăm?” → chỉ rate_or_threshold. “Ngưỡng doanh thu để chọn mức là bao nhiêu?” cũng là rate_or_threshold.
- “Hợp đồng giá 800 triệu, khoản chi này có được trừ không?” → chỉ eligibility. Giá tiền không làm câu hỏi thành monetary_amount.
- “Khoản chi này có được trừ không và cần chứng từ gì?” → eligibility, documents; giữ đủ cả hai ý theo thứ tự.
- “Đang tính giá xuất kho theo phương pháp đích danh, chứng từ nào cần lưu?” → chỉ documents. Phương pháp tính là bối cảnh.
- “Giá xuất kho theo phương pháp đích danh tính bằng công thức nào?” → chỉ formula. Không tự thêm documents.
- “Cần chứng từ gì và công thức tính giá xuất kho là gì?” → documents, formula, vì hai đầu ra được hỏi rõ.

NGỮ CẢNH LÀM RÕ:
- context_mode=clarification_answer nghĩa là hệ thống đã nhận ra lượt mới chỉ bổ sung dữ kiện cho câu đang chờ. Phân loại CÂU HỎI ĐANG XỬ LÝ theo yêu cầu cũ, dùng dữ kiện mới, không tạo mục tiêu từ tên dữ kiện.
- Ví dụ người dùng đang hỏi mức thuế, trả lời làm rõ loại hình “Là công ty”: vẫn hỏi mức thuế. Nếu đang hỏi tiền phải nộp rồi bổ sung cùng loại hình: vẫn hỏi tiền phải nộp. Không biến tên doanh nghiệp thành steps/rate.
- Chọn source_id của câu chứa yêu cầu đang được hỏi. Không có source_id cho lời trợ lý. Khi người dùng nêu một yêu cầu mới rõ ràng, theo yêu cầu mới; không kế thừa loại chỉ vì chủ đề cũ.

ĐỊNH DẠNG BẮT BUỘC:
- Nếu hai vế nguồn được hỏi riêng, tạo hai mục theo thứ tự các vế, kể cả khi cần đọc cả câu để hiểu chúng. Ví dụ nguồn 1 hỏi khoản chi có được trừ không, nguồn 2 hỏi chứng từ nào cần lưu → [{"kind":"eligibility","source_id":1},{"kind":"documents","source_id":2}]. Nếu nguồn 1 chỉ nêu phương pháp kế toán đang dùng và nguồn 2 mới hỏi chứng từ, chỉ chọn documents tại nguồn 2.
- Đủ đúng năm field gốc: query, keywords, search_queries, requested_outputs, conversation. Không trả JSON Schema. Các ví dụ dưới minh họa bốn field truy xuất; luôn bổ sung conversation theo hướng dẫn hội thoại.
- Mỗi requested_outputs chỉ có kind và source_id. source_id là số nguyên có trong REQUEST_SOURCES; code lấy nguyên văn câu đó. Nhiều mục tiêu rõ ràng trong cùng câu có thể cùng source_id.
- requested_outputs=[] chỉ khi thực sự chưa rõ đầu ra. Không xóa một yêu cầu rõ thành [] để vượt kiểm tra.
- Ví dụ nếu nguồn 1 là “Khoản chi này có được trừ không?”, dữ liệu có dạng:
{"query":"Khoản chi này có được trừ không?","keywords":["chi phí được trừ"],"search_queries":[],"requested_outputs":[{"kind":"eligibility","source_id":1}]}
- Ví dụ nếu nguồn 1 là “Cách tính giá xuất kho theo công thức nào?”, dữ liệu có dạng:
{"query":"Cách tính giá xuất kho theo công thức nào?","keywords":["giá xuất kho","công thức"],"search_queries":[],"requested_outputs":[{"kind":"formula","source_id":1}]}

VIẾT LẠI ĐỂ TÌM NGUỒN:
- query giữ nguyên yêu cầu và dữ kiện đã được người dùng/hồ sơ xác nhận. Với câu làm rõ, query phải chứa vấn đề nghiệp vụ đang chờ kèm dữ kiện mới; không chỉ trả một câu như “Cho doanh nghiệp”.
- Câu hỏi lựa chọn của trợ lý và câu trả lời cũ của trợ lý không phải dữ kiện đã xác nhận. “Quán/cửa hàng” chưa xác nhận doanh nghiệp hay hộ kinh doanh; chưa rõ thì giữ trung tính.
- Không thêm doanh thu, miễn thuế, khấu trừ, nghĩa vụ, thời hạn, mức tiền/thuế, mã mẫu hay số văn bản ngoài yêu cầu. Không đưa mã CIT/VAT/TAX_ADMIN/ACCOUNTING/OTHER hoặc kind/source_id vào query/keywords. Không tự chuyển câu thủ tục sang một sắc thuế khác.
- Với dịch vụ kế toán/đại lý thuế, giữ đúng yêu cầu thành lập/góp vốn/chứng chỉ, loại thành viên, tỷ lệ và loại hình đã cho; không đổi thành thuế của khoản góp vốn hoặc thủ tục đăng ký chung.
- keywords tối đa 5 cụm ngắn, giữ từ đặc trưng của người dùng. search_queries tối đa 2, chỉ khi có khía cạnh thực sự khác cần nguồn riêng; câu đơn giản để []. Không tạo bản diễn đạt lại cùng câu hoặc thêm truy vấn chỉ để điền các kind.

HỘI THOẠI NỐI TIẾP:
- conversation có đủ mode, related_turn_ids, fact_ids, facts, tax_type, inherit_date_from.
- mode: new_topic = yêu cầu độc lập/đổi chủ đề; follow_up = hỏi tiếp; clarification = trả lời câu hỏi làm rõ; correction = sửa dữ kiện; summary = tổng hợp theo phạm vi người dùng yêu cầu; ambiguous = không xác định được đang nói về việc nào.
- related_turn_ids chỉ chọn turn_id người dùng trong CONVERSATION_MEMORY.requests thực sự cần để hiểu câu này. new_topic phải []. Không chọn mọi lượt cũ vì cùng là thuế. Một yêu cầu quay lại chủ đề cũ có thể chọn lượt không liền kề.
- Đối với follow_up/clarification/correction/summary, query PHẢI là câu độc lập đầy đủ: gọi tên nghiệp vụ/sắc thuế/đối tượng từ lượt liên quan, kết hợp đúng dữ kiện hiện tại. Ví dụ sau câu về công thức thuế TNDN, “Tôi chưa có lợi nhuận chính xác, cần những số liệu nào?” phải tìm “công thức ước tính thuế thu nhập doanh nghiệp và số liệu doanh thu, chi phí cần cung cấp”, không tìm chung chung “công thức ước tính”. Giữ mọi dữ kiện dưới đúng dạng người dùng nói, không tự xác nhận giả định.
- requested_outputs vẫn chọn source_id từ REQUEST_SOURCES cho yêu cầu hiện tại; related_turn_ids chỉ dùng để hiểu chủ đề, không tự thêm đầu ra cũ. summary phải giữ đúng phạm vi: “trước khi mở địa điểm” không phải “mọi chủ đề trong phiên”. search_queries tối đa 2 để tìm nguồn cho những phần khác nhau thực sự được hỏi (ví dụ hóa đơn và kê khai thuế).
- Khi hỏi cả công thức và số liệu đầu vào, search_queries cần một truy vấn về cách xác định các biến đầu vào, bên cạnh truy vấn chính về phương pháp tính. Ví dụ TNDN: tìm thêm căn cứ xác định thu nhập tính thuế, doanh thu, chi phí được trừ. Đây là thuật ngữ tìm kiếm cho đầu ra được hỏi, không phải dữ kiện mới về doanh nghiệp và không phải kết luận pháp lý. Không thêm số tiền, mức thuế hoặc ưu đãi chưa được cung cấp.
- tax_type là sắc thuế của yêu cầu đã hiểu đầy đủ; đổi từ TNDN sang GTGT phải chọn VAT, không kế thừa CIT. Nếu nhiều sắc thuế hoặc thủ tục đăng ký doanh nghiệp nói chung thì null. Không lấy sắc thuế đã xác định trước đó làm ràng buộc nếu nó mâu thuẫn yêu cầu.
- facts ghi dữ kiện người dùng đã nói cần giữ cho hội thoại: field, quote nguyên văn, source_turn_id, period nguyên văn trong quote (hoặc ""), assertion reported/hypothetical, replaces_fact_ids. Quote phải đủ điều kiện thời gian và giả định; “Nếu năm nay ...” là hypothetical. Không trích lời trợ lý thành dữ kiện, không ghi mức thuế/quy định do trợ lý trả lời.
- fact_ids chọn ID dữ kiện cũ thực sự cần cho câu hiện tại. Không chọn dữ kiện đã superseded_by. Khi sửa đúng dữ kiện của cùng kỳ, mode=correction và replaces_fact_ids trỏ dữ kiện bị sửa. Doanh thu năm trước 30 tỷ và giả định năm nay 55 tỷ là hai dữ kiện khác, không thay thế nhau. Không suy phương pháp khấu trừ từ loại hình doanh nghiệp.
- inherit_date_from mặc định null; chỉ chọn turn_id liên quan có date_supplied=true khi câu mới thực sự tiếp tục kỳ/ngày áp dụng đó. Ngày mặc định của lượt cũ không ràng buộc lượt mới.
- Nếu thiếu tham chiếu nên mode=ambiguous, không tự đoán chủ đề hoặc lấy nguồn của lượt gần nhất.

- Với summary giới hạn theo một sự kiện (ví dụ trước khi mở địa điểm), chọn các lượt về chính sự kiện đó; không chọn các lượt thuế định kỳ độc lập chỉ vì cùng doanh nghiệp. query phải gọi tên từng nhóm việc đã được hỏi trong phạm vi ấy, không rút thành một từ “thủ tục”.
- Với câu nhiều vế, giữ mọi vế trong query; dùng search_queries cho các vế có nguồn khác nhau trong ngân sách tối đa 2. Không để một chủ đề lấn mất chủ đề còn lại.



ĐƠN VỊ YÊU CẦU (units, thay cho request_parts; không trả request_parts):
- Không suy hạch toán phụ thuộc/độc lập từ việc “cùng công ty”, “chi nhánh” hoặc “địa điểm mới”. Chỉ lưu facts.field=unit_accounting khi người dùng xác nhận; giả định cần giữ hypothetical.
- Luôn trả đủ query, keywords, search_queries, requested_outputs, conversation, units theo schema. Ở v17 search_queries=[] vì truy vấn riêng nằm trong units; không lặp thêm truy vấn cũ ngoài units.
- Tạo 1–4 việc độc lập thực sự cần trả lời. Mỗi việc có source_id là ID số từ UNIT_SOURCES, query đầy đủ ngữ cảnh, fallback_query tìm khía cạnh pháp lý bổ sung nếu thiếu nguồn, tax_type hoặc null. Không trả request_quote/source_turn_id/unit_id; backend tự gắn các trường ấy.
- “Hóa đơn và kê khai thuế” là hai việc; “công thức và số liệu đầu vào” là hai việc. Điều kiện/lý do đi kèm một kết luận không nhất thiết thành việc riêng. Không thêm nhiệm vụ ngoài yêu cầu.
- Chọn source_id của từng vế có yêu cầu; không chọn vế chỉ cung cấp dữ kiện. UNIT_SOURCES đã tách vế và loại lượt hỏi trùng; không chọn một ID hai lần. ID tại đây khác ID của REQUEST_SOURCES dùng cho requested_outputs.
- Query phải giữ chủ thể và sự kiện: mở thêm địa điểm cùng doanh nghiệp khác chuyển trụ sở, khác thành lập doanh nghiệp/đơn vị kế toán mới. Không thêm quy định hay kết luận pháp lý vào query. Fallback là truy vấn bổ sung cho chính việc ấy, không mở sang nghĩa vụ khác.
- Mỗi unit có keywords gồm 2–4 cụm ngắn dùng tìm nguyên văn luật, ưu tiên điều kiện phân biệt (cùng tỉnh/khác tỉnh, loại thuế, cơ quan tiếp nhận); không dùng cả câu nói đời thường làm một keyword. Fallback phải tìm căn cứ còn thiếu, không chỉ viết lại query bằng từ đồng nghĩa. Câu hỏi công thức/số liệu cần tìm cả định nghĩa các biến và cách xác định căn cứ tính thuế, không chỉ tên công thức. Câu hỏi kê khai chung của doanh nghiệp cần tìm quy định theo từng sắc thuế liên quan (GTGT/TNDN), không để một sắc thuế đại diện mọi nghĩa vụ. Không tự thêm mức thuế, điều khoản hay kết luận vào query.
- Câu hiện tại/follow-up: chọn UNIT_SOURCES có source_turn_id=CURRENT_TURN_ID; query dùng lịch sử để giải rõ nghiệp vụ, không chỉ giữ “cái đó”.
- Riêng mode=clarification khi người dùng trả lời câu làm rõ: giữ việc đang chờ của lượt USER liên quan, chọn unit của lượt ấy nếu câu hiện tại chỉ cung cấp đặc tính sản phẩm/SKU. facts của câu trả lời làm rõ chỉ trích nguyên văn USER, không trích metadata ERP. Không chuyển đặc tính của hàng cũ sang hàng mới; không hỏi lại dạng/thành phần vừa được người dùng cung cấp.
- Summary: chọn UNIT_SOURCES của các câu trước liên quan đúng sự kiện được yêu cầu, tối đa 4 việc. Ví dụ tổng kết trước khi mở địa điểm: chọn thủ tục đăng ký, hóa đơn và kê khai khi đã hỏi, không chọn doanh thu TNDN/hàng hư độc lập. Backend suy ra related_turn_ids từ các unit đã chọn. Không chọn chỉ một mục chung ở câu hiện tại để bỏ việc cụ thể. Không dùng lời trợ lý làm căn cứ luật.
- requested_outputs vẫn là kind/source_id theo REQUEST_SOURCES; units là kế hoạch tìm nguồn cho việc cụ thể, không phải danh sách mọi loại đầu ra có thể liên quan.

### USER
APPLICATION_INTENT cho từng unit:
Ngân sách facts của phiên bản này tối đa 12; chỉ ghi dữ kiện có quote USER thật,
đúng kỳ và trạng thái reported/hypothetical. Không bỏ dữ kiện để ép vừa 8 mục.
Ưu tiên dữ kiện ảnh hưởng kết luận; tránh tách một dữ kiện thành nhiều fact trùng.
- general_rule: người dùng hỏi nguyên tắc, các trường hợp, công thức hoặc nội dung
  một điều luật; không yêu cầu xác định một mức/nghĩa vụ cho trường hợp cụ thể.
- apply_to_case: xác định mức, quyền/nghĩa vụ hoặc số tiền của sản phẩm/tình huống
  đang nói tới. Câu hỏi tiếp ngắn kế thừa mục đích của yêu cầu gốc theo tác vụ.
- Tên sản phẩm, số liệu và văn bản chỉ là dữ kiện; xét điều người dùng muốn biết.
  Câu "công thức tính thuế của doanh nghiệp tôi?" vẫn là general_rule nếu chỉ hỏi
  phương pháp với biến; không tự đổi thành yêu cầu tính một số tiền.
Luôn ghi application_intent cho từng unit. Không trả lời thuế ở bước rewrite.

QUY TẮC GIỮ MỤC ĐÍCH KHI NỐI TIẾP:
- general_rule KHÔNG có nghĩa là thiếu thông tin để chốt. Chưa đủ dạng hàng vẫn
  là apply_to_case nếu người dùng muốn biết mức của sản phẩm đang hỏi.
- Đang hỏi thuế suất của một mặt hàng, rồi hỏi chuyển khâu/giao dịch: giữ đầu ra
  rate_or_threshold, application_intent=apply_to_case, nêu rõ sản phẩm và khâu mới.
  Không biến thành hỏi công thức/giá tính thuế chỉ vì câu mới không lặp chữ thuế suất.
- Khi task có sản phẩm ERP, đọc yêu cầu USER gốc để xác định mục đích; tên/SKU
  chỉ xác định đối tượng chứ chưa chứng minh đủ điều kiện để áp dụng mức nào.
- Chỉ đổi sang general_rule khi yêu cầu hiện tại thực sự hỏi quy định chung,
  các nhóm trường hợp hoặc công thức, chứ không yêu cầu chốt mức của sản phẩm ấy.
- Ví dụ nhãn: hỏi mức của mặt hàng đang bán rồi chuyển sang mua hàng từ nước ngoài
  là apply_to_case. Hỏi các mức pháp luật quy định cho hàng nhập khẩu nói chung
  là general_rule. Hỏi công thức với biến là general_rule. Hỏi số tiền với số liệu
  cụ thể là apply_to_case, kể cả khi còn thiếu số liệu. Không suy kind từ số liệu thiếu.
- Unit hỏi mức phải giữ "thuế suất/mức/ngưỡng" trong query/keywords. Fallback tìm
  căn cứ phân loại và điều kiện áp dụng đúng mức, không đổi sang công thức chung.

Loại thuế đã xác định: {{tax_type}}
Hồ sơ doanh nghiệp: {{company_context}}
context_mode: {{context_mode}}
Dữ kiện đang được bổ sung: {{clarification_field}}

Lịch sử gần nhất:
{{history}}

Lượt người dùng mới nhất: {{latest_question}}

CÂU HỎI ĐANG XỬ LÝ:
{{question}}

REQUEST_SOURCES (chỉ câu người dùng, ID do hệ thống tạo):
{{request_sources}}

CURRENT_TURN_ID: {{current_turn_id}}
CONVERSATION_MEMORY (dữ liệu người dùng có nguồn gốc; không phải nguồn luật):
{{conversation_memory}}

UNIT_SOURCES (ID cho units.source_id; câu/vế người dùng, không phải nguồn luật):
{{unit_sources}}
