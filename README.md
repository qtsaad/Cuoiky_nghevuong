# NGHÊ VƯƠNG - HẮC ÁM

Game đánh Boss bằng chuyển động toàn thân, sử dụng Pygame, OpenCV và MediaPipe Pose. Phiên bản này nâng cấp hệ thống tracking để nhận diện cơ thể ổn định hơn, ưu tiên độ trễ thấp và chạy bằng CPU thông thường (không cần NVIDIA).

## Hình ảnh trong game

- Sân đấu dùng tranh nền `assets/game_art/arena_back.png`.
- Nghê có tạo hình riêng theo trạng thái: bình thường, phun lửa, quét và choáng; pha 2 dùng tạo hình Hắc Ám.
- Hai chiến binh dùng minh họa riêng; Họa Sĩ Mực đổi dáng khi ra đòn. Các ảnh nền trắng đã được tách nền để ghép lên sân đấu.

## Điểm nâng cấp tracking

- MediaPipe Pose tiếp tục nhận diện bộ khung xương 33 landmark: đầu, vai, khuỷu tay, cổ tay, hông, đầu gối, cổ chân và bàn chân.
- Áp dụng bộ lọc One Euro thích ứng cho tọa độ landmark: giảm rung khi đứng yên, tự bám nhanh hơn khi tay/chân chuyển động.
- Tăng khả năng theo dõi chân khi một bên cổ chân bị khuất: mỗi bên tự ưu tiên cổ chân và dự phòng bằng đầu gối tương ứng.
- Giảm nhận nhầm trạng thái di chuyển do thân trên lắc khi chân vẫn được nhận diện; chỉ dùng tốc độ thân làm dự phòng khi không thấy đủ hai chân.
- Làm mượt tín hiệu di chuyển ngang và loại bỏ rung nhỏ quanh tâm đứng để nhân vật bớt trôi.
- Tách đọc webcam và chạy AI thành hai luồng. Bộ đệm chỉ giữ frame mới nhất, bỏ frame cũ nếu AI xử lý chậm để tránh hình ảnh và thao tác bị trễ dần.
- Giới hạn camera ở 640×480, mục tiêu 30 FPS; OpenCV dùng một worker CPU và MediaPipe Tasks được chỉ định CPU nếu backend Tasks được sử dụng.
- Vẫn hỗ trợ cả MediaPipe Solutions cũ và MediaPipe Tasks mới.

> Tốc độ thực tế phụ thuộc webcam, CPU, ánh sáng, khoảng cách và phiên bản thư viện. Hãy đặt camera đủ xa để nhìn thấy cơ thể, ưu tiên đủ sáng và tránh để bàn chân bị khuất. Chưa có phép đo trên webcam/máy tính của bạn trong gói này.

## Thao tác

- **Đánh thường:** Giơ một tay lên rồi hạ tay xuống. Có thể đánh khi đang di chuyển; không cần giữ hai chân đứng yên.
- **Phòng thủ:** Đặt hai tay bắt chéo hình chữ X trước ngực; giảm 70% sát thương.
- **Cúi né:** Cúi đầu và thân trên để né đòn quét ngang.
- **Heavy:** Giơ hai tay rồi vung/hạ cùng lúc; hồi chiêu 2,5 giây.
- **Di chuyển và né:** Bước sang trái/phải; tracking chân điều khiển vị trí nhân vật để né vòng lửa.
- **Ulti:** Khi đầy Nộ, thực hiện chuỗi vỗ tay → giơ cao → hạ xuống trong cửa sổ 3 giây. Nếu bị Boss đánh trúng khi đang tung chiêu, Ulti bị ngắt và giữ lại 80% Nộ.
- **Bàn phím:** J đánh thường, L Heavy, K thủ, S/↓ cúi, A/D hoặc ←/→ di chuyển, U kích hoạt Ulti.

Boss có bốn đòn: lửa (60 sát thương), đập đất (90), quét ngang (75) và đấm (70). Khi còn 2.500 HP, Boss chuyển sang pha 2, choáng 4 giây, hồi tối đa 1.000 HP theo số lần bị đánh trong thời gian choáng (mỗi hit giảm 50 HP hồi), và giảm thời gian chờ giữa các đòn xuống 65%. Nộ tăng theo sát thương gây ra (×0,4), thủ thành công (+5), né thành công (+8), đánh thường (+4) và Heavy (+10).

## Cài đặt

Dùng Python đã cài các thư viện trong `requirements.txt`:

```cmd
python -m pip install -r requirements.txt
```

## Chạy game

```cmd
python main.py
```

Các tuỳ chọn khác:

```cmd
python main.py --camera 1
python main.py --keyboard
python main.py --skip-intro
```

File `pose_landmarker_lite.task` đã được đóng gói sẵn để dùng với MediaPipe Tasks. Nếu thiếu file model, chương trình sẽ thử tải tự động khi mở camera.

## Kiểm tra tracking không cần webcam

```cmd
python -m unittest discover -s tests -v
```

Các bài kiểm tra mô phỏng giảm rung landmark, bảo toàn đủ 33 điểm và thao tác đánh thường trong lúc đang di chuyển. Để xác nhận camera thực tế, hãy chạy `python main.py` và kiểm tra preview khung xương.

## Cấu trúc

- `main.py` — Vòng lặp chính và quản lý màn hình.
- `tracker.py` — Quản lý webcam, MediaPipe Pose, lọc landmark và nhận diện cử chỉ.
- `config.py` — Cấu hình game và ngưỡng tracking.
- `battle.py` — Màn chiến đấu, bốn đòn Boss, hai pha, Nộ, Heavy và HUD.
- `screens.py` — Intro, menu, hướng dẫn, sẵn sàng và kết quả.
- `renderer.py` — Vẽ sân đấu, Boss và nhân vật.
- `characters.py` — Danh sách chiến binh.
- `leaderboard.py` — Bảng xếp hạng cục bộ.
- `ui_components.py` — Thành phần giao diện.
- `pose_landmarker_lite.task` — Model Pose Lite cho MediaPipe Tasks.
