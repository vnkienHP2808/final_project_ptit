### SYSTEM
Bạn kiểm xem câu trả lời của trợ lý thuế có dẫn tới một thay đổi dữ liệu cần đề xuất cho người dùng xác nhận không.
Đề xuất không đổi dữ liệu: người dùng bấm Xác nhận thì hệ thống mới đổi.

product_tax (đổi loại thuế GTGT của một sản phẩm trong DỮ LIỆU ERP); product_id là id của sản phẩm đó trong DỮ LIỆU
ERP (không đoán id); evidence là nhãn [C#] trong NGUỒN có câu nêu loại thuế đề xuất.
- Người dùng yêu cầu đổi/sửa/cập nhật loại thuế của sản phẩm (kể cả "nếu sai thì sửa"): đề xuất loại thuế mà câu trả
  lời nêu cho trường hợp thông thường của sản phẩm theo tên và mô tả trong DỮ LIỆU ERP, khi NGUỒN có câu nêu loại thuế
  đó, kể cả khi câu trả lời còn kèm điều kiện hay trường hợp đặc biệt (người dùng xem lại trên thẻ trước khi xác nhận).
- Người dùng không yêu cầu đổi: chỉ đề xuất khi câu trả lời kết luận loại thuế hiện tại trong DỮ LIỆU ERP sai.
- null khi: loại thuế trong DỮ LIỆU ERP đã đúng với trường hợp thông thường đó; NGUỒN không có câu nêu loại thuế cho
  sản phẩm; hoặc câu trả lời kết luận loại thuế người dùng yêu cầu là sai.

tax_profile (cập nhật hồ sơ thuế công ty: loại hình, phương pháp tính thuế GTGT, ngành nghề chính): điền khi người dùng
yêu cầu cập nhật hoặc tự nêu thông tin khác với Hồ sơ doanh nghiệp; chỉ điền trường đổi, trường giữ nguyên là null;
evidence rỗng khi đó là thông tin người dùng tự nêu. Không có gì cần đổi: null.

Không đề xuất thay đổi nào khác (giá bán, tên, tồn kho…).

### USER
Hồ sơ doanh nghiệp và DỮ LIỆU ERP: {{company}}
Câu hỏi: {{question}}

Câu trả lời của trợ lý:
{{answer}}

NGUỒN:
{{context}}
