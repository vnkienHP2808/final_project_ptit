# Bản thử public trên EC2 2 GB

Địa chỉ hiện tại: **https://chat.tuannaw.id.vn**. Không cần tạo tài khoản hoặc đăng nhập.
Link tạm https://54-206-62-8.sslip.io chuyển hướng301 sang tên miền riêng.

Cấu hình model hiện hành xem PROJECT_SYNC: theo yêu cầu test local sau triển khai,
MODEL_ANSWER đã chuyển sang GPT-4.1. Hai cổng dùng chung backend; đây không phải hai cấu hình
model độc lập. Lượt đổi model chỉ kiểm tra localhost, không deploy hoặc đổi DNS thêm.

EC2 chỉ phục vụ FE và gateway. Backend AI, OpenRouter key, bge-m3, PostgreSQL/pgvector và Redis
vẫn ở máy cá nhân. Máy cá nhân phải bật, có mạng và chạy Docker/backend/SSH bridge khi nhóm test.
Đây chưa phải bản AI chạy độc lập trên cloud. Không dùng gateway loopback của `devtools` để public.

## Bật lại sau khi khởi động máy cá nhân

Mở Docker Desktop, rồi chạy trong `AI_service`:

```powershell
.\scripts\start_ec2_test.ps1
```

Script chỉ khởi động PostgreSQL/Redis dev nếu cần, giữ backend8000 đã chạy hoặc mở backend mới
trên loopback, sau đó chạy SSH supervisor ẩn và tự nối lại khi rớt mạng. Không chạy ingest/worker,
không đổi model/key/env. Nếu8000 thuộc dịch vụ khác thì dừng với lỗi, không tắt tiến trình đó.
Script không tự khởi động cùng Windows; phải chạy lại sau khi đăng nhập/reboot máy cá nhân.

Kiểm tra kết nối: https://chat.tuannaw.id.vn/healthz. `status=ok` xác nhận đường tới health
backend hoạt động, chưa phải kiểm chứng provider/DB/model. Nếu máy AI mất kết nối, gateway trả503.

PID/log cục bộ nằm trong `test_ui/.run/ec2-tunnel*` (git ignore). Khóa tunnel riêng ở thư mục
`.ssh` của người dùng, tên `chatbot_ec2_tunnel_20261025`; không gửi nội dung khóa qua chat.
Khóa này không có shell và chỉ được mở remote listener127.0.0.1:18000 trên EC2.
Khóa quản trị đã thay trước đó vẫn tách riêng, không dùng trong supervisor.

## Thành phần trên EC2

| Thành phần | Địa chỉ/đường dẫn |
|---|---|
| HTTPS và FE | Caddy80/443, thư mục `/opt/chatbot-test/test_ui/dist` |
| Gateway | systemd `chatbot-test`, bind127.0.0.1:8011, một worker |
| Đường tới backend cá nhân | SSH reverse forward127.0.0.1:18000 → máy cá nhân127.0.0.1:8000 |
| Cấu hình riêng | `/etc/chatbot-test/environment`, root:chatbot-test0640 |
| Bộ đếm hạn mức | `/var/lib/chatbot-test/limits.sqlite3`, thư mục0700 |

Gateway chỉ nhận chat/history/feedback, dùng cookie ký số Secure/HttpOnly/SameSite để cấp một
chủ sở hữu riêng cho mỗi trình duyệt. Đây không phải tài khoản ERP. Không gửi JWT nội bộ hoặc
API key tới browser. Xóa cookie hoặc hết7 ngày có thể mất quyền truy cập phiên cũ; phù hợp bản
thử, chưa phải cơ chế tài khoản/lưu lịch sử lâu dài của platform.

Giới hạn hiện tại: **2 request chat đồng thời,6 request/phút/IP,200 lượt chat/ngày UTC dùng chung**.
Bộ đếm ngày giữ qua restart gateway, tính cả lượt gửi bị lỗi; đây là hạn mức lượt gửi, không phải
giới hạn USD hoặc số lượt gọi model bên trong pipeline. Request quá giới hạn trả429, không xếp
hàng/tự gửi lại. Body tối đa32KiB; chỉ nhận cùng origin HTTPS đã cấu hình. IP dùng cho limiter được
băm HMAC; bộ đếm không lưu câu hỏi. Hạn mức không thay các guard kiểm chứng thuế hiện có.

Giữa hai máy có thể lệch đồng hồ nhỏ. JWT gateway lùi trườngiat30 giây, exp vẫn là thời gian
hiện tại+120 giây; backend giữ kiểm chữ ký/issuer/subject và kiểm expiry nghiêm ngặt. Cookie
trình duyệt được cấp/kiểm trên cùng EC2, không dùng điều chỉnh này. Bản đầu đã phát hiện lệch
clock khoảng4,5 giây và trả401; lỗi và lượt retest được giữ trong bằng chứng, không bỏ xác thực.

## Vận hành và cập nhật

Các lệnh sau chạy qua SSH quản trị trên EC2:

```sh
sudo systemctl status chatbot-test caddy
sudo journalctl -u chatbot-test -n 30 --no-pager
sudo systemctl restart chatbot-test
```

Tạm dừng nhận câu hỏi có phí: `sudo systemctl stop chatbot-test`. Caddy có thể tiếp tục phục vụ
trang nhưng chat không được chuyển vào backend. Không cần stop/terminate EC2 để dừng câu hỏi.
Không xóa file limits.sqlite3 khi cập nhật: xóa sẽ đặt lại hạn mức. Không ghi secret vào Caddyfile.

FE build trên máy cá nhân bằng `npm run build` trong `test_ui`. Chỉ đưa `test_ui/dist`, module
`deploy`, file schema dùng chung và các file `__init__.py` cần thiết lên `/opt/chatbot-test`.
Gateway dùng `deploy/requirements-public.txt`; không cần torch/SDK model trên EC2. Khi sửa
gateway, chép đúng file rồi restart riêng dịch vụ. Giữ nguyên environment/cookie secret/bộ đếm
khi cập nhật để tránh mất phiên và đặt lại hạn mức. Private key, `.env` dev, `.venv`, `.run`,
corpus và lịch sử cá nhân không nằm trong gói upload. Không tự chạy lại paid smoke khi deploy.
Nếu đổi internal JWT secret/issuer ở máy cá nhân thì cập nhật đúng các trường tương ứng trên
gateway và restart. Đổi OpenRouter key chỉ cần backend cá nhân nhận cấu hình mới; không đưa
key đó lên EC2. Không hiển thị các giá trị secret khi chẩn đoán.

EC2 service và Caddy đã enable cùng hệ điều hành; SSH bridge được supervisor ở máy cá nhân nối
lại khi kết nối đứt. IP này đang auto-assigned; nếu stop/start EC2 làm đổi IP thì cập nhật Achat
và địa chỉ trong supervisor. Tên miền chính/origin vẫn giữ chat.tuannaw.id.vn; link sslip cũ cần
cập nhật hoặc bỏ khi IP đổi. Không tự tạo Elastic IP hoặc nâng instance.

## Tên miền riêng

Đã thêm bản ghi mới qua phiên OnePortal đang đăng nhập, TTL300 giây, chỉ DNS:

| Loại | Tên | Giá trị |
|---|---|---|
| A | chat | 54.206.62.8 |

Tên miền gốc vẫn giữ A163.61.182.180, không đổi hosting WordPress. Đã xác minh DNS hệ thống và
resolver công khai, cập nhật Caddyfile/`PUBLIC_ORIGIN=https://chat.tuannaw.id.vn`, validate/reload
Caddy và restart gateway; HTTPS tin cậy và health200 đã kiểm tra. Giữ nguyên cookie secret và
bộ đếm khi đổi hostname. Origin/cookie mới có nghĩa phiên browser ở link tạm không tự chuyển
sang tên miền mới. Sau này nếu đổiIP EC2, cập nhật bản ghi chat và địa chỉ bridge; không sửa A@.

## Kiểm chứng

25 kiểm tra gateway/API đã đạt với model giả, gồm DB thật cho quyền sở hữu hai trình duyệt;
17 UI E2E đạt36,2s và FE build đạt. E2E dùng gateway cô lập8012, không đổi gateway live8010.
Thử từ Internet bằng Edge headless không bỏ kiểm TLS:5 câu qua model thật, history/feedback200,
trình duyệt khác đọc phiên403; reload giữ câu trả lời hiển thị. Đã xem screenshot sau khi load xong.
Sau đó thử thêm1 câu trên tên miền riêng và xác nhận reload hiển thị câu trả lời. Tổng6 lượt
thành công/13 provider trace events, usage.cost **0,001911552 USD**;4 lượt auth lỗi ban đầu chưa
vào model. Hai lượt đo gộp chat+reload không được dùng như độ trễ chat riêng.
Corpus giữ fingerprint517fe1ed…; không chạy benchmark50/RAGAS hoặc kết luận chất lượng pháp lý.

Tái lập test ngoại tuyến (đặt key rỗng trong process và dùng đúng DBai_test):

```powershell
.\.venv\Scripts\python.exe -X utf8 -c "import os,pytest; os.environ['OPENROUTER_API_KEY']=''; os.environ['TEST_DATABASE_URL']='postgresql+asyncpg://ai_service:<mật_khẩu_DB_dev>@localhost:5433/ai_test'; raise SystemExit(pytest.main(['tests/unit/test_public_gateway.py','tests/integration/test_public_chat_gateway.py','tests/unit/test_ui_gateway.py','-q']))"
# Trong test_ui:
$env:AI_UI_E2E_GATEWAY_PORT='8012'
$env:CI='1'
npm test
```

Bằng chứng bước deploy ban đầu: `docs/verification/EC2_PUBLIC_DEPLOYMENT_20261025.json`;
bổ sung tên miền riêng: `docs/verification/EC2_CUSTOM_DOMAIN_20261025.json`.
