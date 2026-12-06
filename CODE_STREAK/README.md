# CODE STREAK v1.14 — Windows 11

Ứng dụng desktop Python/PySide6, giao diện tối đen–cam, lưu nhật ký cục bộ bằng SQLite.

## Cài đặt / cập nhật

1. Giải nén thư mục `CODE_STREAK` vào vị trí cố định, ví dụ `D:\CODE STREAK`.
2. Chạy `install.bat` để cài thư viện cần thiết, tạo icon lửa, shortcut Desktop và cập nhật tự khởi động Windows.
3. Sau khi cài, widget streak sẽ tự xuất hiện khi đăng nhập Windows. Có thể mở thủ công bằng shortcut `CODE STREAK Widget` trên Desktop.
4. Sau khi xác nhận bản mới hoạt động, có thể xóa thư mục phiên bản cũ. Không xóa thư mục mà shortcut Startup mới đang trỏ tới.

## Tắt máy và lưu streak

Sau khi chạy `install.bat`, trình cài đặt tạo shortcut **TAT MAY va LUU STREAK** trên Desktop. Đây là cách chính để tắt máy sau khi xử lý nhật ký học tập.

Luồng hoạt động:

1. Mở shortcut Desktop (hoặc chạy `run_shutdown.bat`).
2. Chọn **HỌC RỒI** để nhập kiến thức và số phút, hoặc **CHƯA** để bỏ qua việc ghi nhận học. Nếu đã xác nhận học trong ngày, ứng dụng bỏ qua bước hỏi học.
3. Ứng dụng hiện hộp thoại thứ hai với nút **XÁC NHẬN TẮT MÁY** và **HỦY — QUAY LẠI WINDOWS**.
4. Chỉ khi nhấn **XÁC NHẬN TẮT MÁY**, Windows mới nhận lệnh tắt máy. Nếu hủy, máy vẫn hoạt động bình thường.

Lựa chọn **CHƯA** không ghi thất bại ngay. Ngày không học chỉ được ghi nhận sau khi ngày đó kết thúc, thông qua cơ chế đối soát lúc nửa đêm hoặc lần mở ứng dụng tiếp theo.

**Lưu ý:** Nút tắt máy mặc định của Windows, lệnh `Alt+F4`, hoặc lệnh tắt máy từ nơi khác không chạy luồng xác nhận này. Hãy dùng shortcut Desktop riêng nếu muốn CODE STREAK hỏi và lưu trước khi tắt máy. Ứng dụng không thay thế hoặc chiếm quyền nút nguồn vật lý.

## Widget streak trên Desktop

- Widget nhỏ nền tối, viền cam, icon lửa bên trái và số ngày streak bên phải.
- Widget tự cập nhật định kỳ và dùng chung `code_streak.db` với ứng dụng chính.
- Kéo widget bằng chuột trái để đổi vị trí; vị trí được lưu và khôi phục ở lần chạy sau.
- Nhấp widget để mở cửa sổ CODE STREAK; widget tự ẩn. Khi đóng cửa sổ chính và xác nhận thoát, widget hiện lại đúng vị trí cũ. Nhấp widget lần nữa để mở app.
- Nút × nhỏ ở góc trên bên phải tắt hẳn widget. Nhấp chuột phải cũng có mục mở app hoặc tắt widget.
- Widget dùng khóa tiến trình để không thể mở nhiều widget cùng lúc; nếu đang chạy, lần mở shortcut tiếp theo sẽ tự kết thúc.
- Widget tự khởi động cùng Windows. Chạy `uninstall_startup.bat` nếu muốn bỏ tự khởi động.
- File `flame.ico` là icon dùng cho shortcut tắt máy và widget; giữ file này trong thư mục CODE STREAK.

## Phím tắt phụ

- **`Alt + S`**: vẫn được giữ như cách phụ để mở luồng xác nhận học và tắt máy, nếu Windows đăng ký được tổ hợp này.
- **`Ctrl + Shift + X`**: thoát CODE STREAK ngay lập tức, không hỏi xác nhận. Các giao dịch SQLite đã commit vẫn còn; nội dung đang nhập hoặc thao tác chưa lưu có thể bị mất.

## Chức năng chính

- Hiển thị số ngày streak và câu nhắc học ngẫu nhiên.
- Có nhật ký streak với kiến thức, thời lượng và thời điểm lưu cho ngày học thành công.
- Nút `OK` và nút đóng cửa sổ dùng hộp thoại xác nhận thoát.
- Nút `TẮT MÁY & LƯU STREAK` trong ứng dụng chạy cùng luồng với shortcut Desktop.
- Màn hình xác nhận học có các lựa chọn HỌC RỒI / CHƯA; xác nhận học yêu cầu nội dung kiến thức và thời lượng.
- Bản ghi ngày không học dùng ngày lịch bị bỏ lỡ, không lấy giờ phút lúc mở máy để đại diện cho ngày thất bại.
- Ứng dụng nhận sự kiện Windows Resume / mở khóa để thử đưa cửa sổ lên trước.
- Việc tắt máy qua shortcut riêng chỉ được thực hiện sau xác nhận thứ hai. Tắt máy bằng các cách mặc định khác của Windows không bị can thiệp.

## Dữ liệu

Nhật ký được lưu trong `code_streak.db` cạnh `main.py`. ZIP không chứa cơ sở dữ liệu test. Xóa file `code_streak.db` khi ứng dụng đã đóng nếu muốn bắt đầu dữ liệu mới.

## Gỡ shortcut tự khởi động

Chạy `uninstall_startup.bat`. Thao tác này chỉ xóa shortcut tự khởi động, không xóa thư viện Python hoặc file nhật ký.


## v1.14 — Quản lý một tiến trình duy nhất
- Chỉ một tiến trình CODE STREAK quản lý giao diện tại cùng thời điểm.
- Chạy lại `run.bat` sẽ kích hoạt cửa sổ app đang có thay vì mở thêm cửa sổ.
- Chạy lại `run_shutdown.bat` không tạo thêm luồng/hộp thoại tắt máy.
- Chạy `run_widget.bat` sẽ ưu tiên widget, ẩn cửa sổ app và hủy an toàn hộp thoại/luồng SHUTDOWN đang mở.
- Khi widget đang hiển thị, các lệnh APP/SHUTDOWN từ bên ngoài không làm widget biến mất.
- Click widget vẫn mở app; đóng app theo xác nhận sẽ đưa widget về vị trí đã lưu.


## v1.14.1 — Sửa lỗi khởi chạy và IPC
- Chuyển `QLocalServer` và `QLocalSocket` sang import từ `PySide6.QtNetwork`.
- Sửa ký tự kết thúc lệnh IPC để các tiến trình gửi/nhận APP, SHUTDOWN, WIDGET đúng cách.


## v1.14.2 — Khóa một tiến trình duy nhất
- Dùng QLockFile làm cơ chế quyết định duy nhất tiến trình được phép tạo giao diện.
- Tiến trình chạy sau chỉ chuyển lệnh APP/SHUTDOWN/WIDGET qua local socket.
- Nếu không liên lạc được với tiến trình đang giữ khóa, tiến trình mới thoát thay vì mở cửa sổ thứ hai.
- Khóa và máy chủ IPC được giải phóng khi ứng dụng thoát bình thường.
