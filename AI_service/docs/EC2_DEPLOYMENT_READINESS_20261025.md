# Kiểm tra EC2 trước triển khai chatbot thử nghiệm

Ngày kiểm tra ban đầu: 25/10/2026. Nội dung điều kiện bên dưới giữ lại ảnh chụp trước triển khai.

**Cập nhật sau yêu cầu deploy:** bản thử đã chạy tại **https://chat.tuannaw.id.vn**. EC22GB chỉ
chạy FE/Caddy/gateway; máy cá nhân chạy backend/RAG qua SSH riêng và phải bật khi test.
Đã kiểm tra HTTPS, gửi câu hỏi thật, history/feedback và cách ly browser. Xem trạng thái hiện hành
ở `deploy/README.md` và hai bằng chứng `EC2_PUBLIC_DEPLOYMENT_20261025.json`,
`EC2_CUSTOM_DOMAIN_20261025.json`. Các câu “chưa” phía dưới là trạng thái kiểm tra ban đầu.

**Lựa chọn RAM:** giữ EC2 t4g.small 2 GB, không nâng cấu hình. Phương án EC2 làm cổng truy cập,
máy cá nhân chạy backend/RAG qua kết nối riêng đã được triển khai theo cập nhật phía trên;
máy cá nhân phải bật khi nhóm test.

## Máy chủ được cung cấp

| Thuộc tính | Kết quả xác minh |
|---|---|
| Máy chủ | EC2 tại `54.206.62.8` |
| Instance type / region | IMDSv2 xác nhận `t4g.small` / `ap-southeast-2` |
| Hệ điều hành | Ubuntu 24.04.5 LTS |
| Kiến trúc | `aarch64` (ARM64) |
| RAM hệ thống | Tổng 1,8 GiB, available khoảng 1,5 GiB tại thời điểm kiểm tra |
| Swap | Chưa có |
| Ổ gốc | 29 GiB, còn khoảng 26 GiB |
| Docker | Chưa có trong PATH |
| Truy cập | SSH tài khoản ubuntu và sudo không tương tác hoạt động |
| Port đang lắng nghe trong OS | SSH22, DNS resolver nội bộ53; chưa có dịch vụ chatbot |

Thông số là ảnh chụp thời điểm kiểm tra, không phải kết quả load test.

## Khóa truy cập

Người dùng đã gửi private key trong hội thoại. Không sao chép nội dung khóa vào repository,
log hoặc tài liệu. Dùng file khóa đã có trên máy người dùng để kiểm tra truy cập, sau đó tạo
một khóa Ed25519 mới trong thư mục `.ssh` của chính người dùng, bên ngoài repository.

Đã thêm public key mới, đăng nhập thành công bằng khóa mới, sau đó thu hồi đúng public key
cũ trong authorized_keys của ubuntu và root, giữ các dòng khác. Các bản sao authorized_keys
trước thay đổi được giữ với quyền0600 trên server để phục hồi cấu hình; không chứa private key.
Đăng nhập ubuntu bằng khóa mới đạt; khóa cũ bị từ chối cho cả ubuntu và root. Không tạo/xóa tài
nguyên AWS Key Pair; vì vậy tên Key Pair trong EC2 Console có thể vẫn là tên lúc launch.

Khóa mới có tên `chatbot_ec2_20261025_54_206_62_8` trong thư mục `.ssh` trên máy người dùng.
Không gửi private key mới qua chat. File khóa cũ trên máy người dùng không bị ghi đè hoặc xóa.

## Điều kiện trước khi chạy toàn bộ chatbot độc lập

1. Chọn cấu hình đủ RAM. Bge-m3 đang chạy cục bộ; 2 GB không phù hợp cho nguyên stack hiện tại
   gồm model, API, PostgreSQL/pgvector và Redis. Đề xuất tối thiểu khởi điểm 8 GB cho nhóm thử,
   một tiến trình backend, giới hạn đồng thời thấp; vẫn cần đo peak RAM và độ trễ trên máy đích.
   Không dùng swap để tuyên bố 2 GB tương đương máy 8 GB. Không đổi embedding model hoặc vector
   chỉ để vừa RAM, vì sẽ làm thay đổi cơ sở truy hồi đang đánh giá.
2. Nếu giữ t4g.small, có thể thiết kế bản thử với máy cá nhân xử lý RAG qua kết nối riêng có
   xác thực; máy cá nhân phải luôn chạy. Đây là phương án khác với triển khai AI độc lập.
   Người dùng đã chọn tạm giữ2GB; kết nối này vẫn chưa được cấu hình.
3. Sau khi chọn kiến trúc, chuẩn bị gateway public dành riêng cho bản thử không đăng nhập:
   API key/JWT nội bộ ở server, chỉ mở chat/history/feedback, giới hạn lưu lượng và đồng thời,
   tách phiên của từng trình duyệt. Gateway dev hiện kiểm tra loopback và chưa sẵn sàng public;
   không bỏ kiểm tra Host/Origin một cách trực tiếp để đưa nó ra Internet.
4. Kiểm tra image và dependency ARM64; JEV là extra `jev` của pyproject. Dockerfile hiện chỉ
   cài requirements cơ sở, chưa bao gồm typesafe-sdk và build FE/gateway public. Chưa xác nhận
   toàn bộ dependency cài/chạy được trên ARM bằng một build thực.
5. Đóng gói backend, FE, PostgreSQL/pgvector, Redis và reverse proxy HTTPS. Không chạy ingest,
   re-chunk hoặc đổi embedding. Sao lưu/restore corpus đã có, kiểm fingerprint trước/sau;
   không cần mang lịch sử hội thoại cá nhân lên bản public để thử.
6. Cấu hình secret riêng, quyền file và backup; không tải nguyên `.env` dev lên server.
   Chỉ mở80/443 qua reverse proxy; DB/Redis/API nội bộ. Cần kiểm tra AWS security group trước
   nghiệm thu; danh sách socket trong OS chưa chứng minh các port Internet được mở.
7. Cấu hình DNS cho `chat.tuannaw.id.vn` nếu người dùng chọn subdomain này và có quyền DNS.
   Hiện chưa sửa DNS hoặc hosting WordPress, chưa yêu cầu chứng chỉ TLS.
8. Kiểm tra không phí trước, rồi smoke API thật nhỏ theo ngân sách đã cho phép. Benchmark50
   vàng/RAGAS vẫn hoãn; một bản deploy chạy được không chứng minh chất lượng tư vấn đã đạt.

Không tự stop/resize/reboot/terminate instance, tạo thêm tài nguyên tính phí hoặc đổi CPU credit
specification. Giá VPS Việt Nam đã trao đổi trước không phải báo giá EC2 Sydney. Khi người dùng
chọn nâng máy, cần chốt giá AWS theo vùng, kỳ tính phí, EBS, IPv4 và điều kiện credit/trial trước
khi đổi. Chế độ Unlimited hiện tại có thể phát sinh phí surplus CPU credits.

Nguồn chính thức:

- [EC2 general purpose specifications](https://docs.aws.amazon.com/ec2/latest/instancetypes/gp.html)
- [Thay public key trên EC2 Linux](https://docs.aws.amazon.com/us_en/AWSEC2/latest/UserGuide/replacing-key-pair.html)
- [EC2 On-Demand và CPU credits](https://aws.amazon.com/ec2/pricing/on-demand/)

## Lệnh kiểm tra lại

Chạy SSH bằng đường dẫn khóa mới trên máy người dùng, không đưa private key vào câu lệnh.
Trên server, các lệnh đọc sau không gọi model hoặc thay dữ liệu:

```sh
uname -m
free -h
df -h /
cat /etc/os-release
command -v docker
ss -lnt
```

Chưa chạy test phần mềm mới vì chưa sửa runtime; các test595/139 ở mốc hội thoại trước vẫn là
kết quả lịch sử riêng. Không phát sinh request JEV/GPT/RAGAS trong kiểm tra EC2 này.
