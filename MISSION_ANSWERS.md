# Day 14 Lab — Mission Answers

## Part 1 — Localhost vs Production

### Exercise 1.1 — Anti-patterns trong bản develop

1. [Dòng 17–18](01-localhost-vs-production/develop/app.py#L17) ghi cứng API key mẫu và chuỗi kết nối có mật khẩu. Nếu dùng thông tin thật theo cách này, bất kỳ ai có quyền đọc mã nguồn hoặc lịch sử Git đều có thể thấy chúng.
2. [Dòng 21–22](01-localhost-vs-production/develop/app.py#L21) đặt `DEBUG` và `MAX_TOKENS` trong mã nguồn, khiến việc đổi cấu hình giữa các môi trường phải sửa code. Khi chạy trực tiếp bằng `python app.py`, `reload=True` ở dòng 53 còn bật theo dõi file và tự khởi động lại khi code đổi.
3. [Dòng 33–38](01-localhost-vs-production/develop/app.py#L33) dùng `print()` để ghi câu hỏi, câu trả lời và giá trị API key mẫu. Log khó lọc theo trường và có thể làm lộ dữ liệu nếu áp dụng cách này với request hoặc key thật.
4. [Dòng 42–43](01-localhost-vs-production/develop/app.py#L42) ghi rõ app thiếu health check. Nền tảng triển khai cần một endpoint chuyên dụng để kiểm tra tiến trình và quyết định khi nào nên khởi động lại.
5. [Dòng 51–52](01-localhost-vs-production/develop/app.py#L51) cố định `localhost:8000`. Bind loopback khiến app không nhận được kết nối từ bên ngoài container, còn cổng cố định không dùng được giá trị `PORT` do nền tảng cấp.
6. [Dòng 13](01-localhost-vs-production/develop/app.py#L13) tạo app mà không khai báo lifecycle riêng để dọn tài nguyên khi tắt. Uvicorn vẫn có cơ chế shutdown mặc định.

### Exercise 1.2 — Chạy bản develop

Chạy cả hai bản bằng Uvicorn với Python 3.13.5 trên Windows. Dùng cổng loopback trống do hệ điều hành cấp cho từng lần chạy. Bản develop nhận `question` qua query string.

```text
POST http://127.0.0.1:58210/ask?question=Hello
HTTP 200
{"answer":"Agent đang hoạt động tốt! (mock response) Hỏi thêm câu hỏi đi nhé."}

GET http://127.0.0.1:58210/health
HTTP 404
{"detail":"Not Found"}

GET http://127.0.0.1:58210/ready
HTTP 404
{"detail":"Not Found"}
```

### Exercise 1.3 — So sánh với bản production

| Hạng mục | Develop | Production | Vì sao quan trọng |
| --- | --- | --- | --- |
| Cấu hình | API key, cổng và cấu hình debug được ghi cứng. | [`config.py`](01-localhost-vs-production/production/config.py) đọc biến môi trường. [`app.py` dòng 193–198](01-localhost-vs-production/production/app.py#L193) dùng host, cổng và debug từ settings khi chạy trực tiếp. | Dùng cùng code giữa các môi trường và cấp secret lúc chạy. |
| Health và readiness | `/health` và `/ready` trả 404 trong lần thử. | [`/health` dòng 135](01-localhost-vs-production/production/app.py#L135) báo tiến trình còn sống. [`/ready` dòng 152](01-localhost-vs-production/production/app.py#L152) kiểm tra cờ sẵn sàng. | Phân biệt tiến trình còn sống với app đã sẵn sàng nhận traffic. |
| Logging | `print()` ghi cả key mẫu và nội dung request. | [Dòng 28–32](01-localhost-vs-production/production/app.py#L28) cấu hình log theo định dạng JSON. [Dòng 110–122](01-localhost-vs-production/production/app.py#L110) ghi sự kiện và độ dài payload. | Log theo trường dễ lọc và hạn chế đưa nội dung nhạy cảm vào log. |
| Shutdown | Dựa vào shutdown mặc định của Uvicorn. | [Lifespan dòng 39–73](01-localhost-vs-production/production/app.py#L39) có pha startup và shutdown, hạ cờ readiness khi tắt. | Có nơi để dọn tài nguyên trong quá trình tắt có kiểm soát. So sánh mục này dựa trên code. |

Bản production nhận JSON body. Kết quả từ lần chạy local:

```text
GET http://127.0.0.1:58223/health → HTTP 200, status: ok
GET http://127.0.0.1:58223/ready → HTTP 200, {"ready":true}
POST http://127.0.0.1:58223/ask với {"question":"Hello"} → HTTP 200
{"question":"Hello","answer":"Tôi là AI agent được deploy lên cloud. Câu hỏi của bạn đã được nhận.","model":"gpt-4o-mini"}
```

## Part 2 — Docker

### Exercise 2.1 — Dockerfile develop

1. Base image là `python:3.11`, bản Python đầy đủ.
2. Working directory là `/app`. Các đường dẫn tương đối trong các bước tiếp theo dùng thư mục này.
3. `COPY requirements.txt` và bước cài dependency đứng trước phần copy source để Docker tái sử dụng layer cài đặt khi chỉ đổi code.
4. `CMD` là lệnh hoặc đối số mặc định có thể thay khi chạy container. `ENTRYPOINT` xác định executable mặc định, có thể đổi bằng `docker run --entrypoint`. Image này chỉ đặt `CMD ["python", "app.py"]`.

### Exercise 2.2–2.3 — Chạy container và so sánh image

Stage builder của bản production dùng `python:3.11-slim`, cài `gcc`, `libpq-dev` và Python dependencies. Stage runtime dùng base slim, chỉ mang các Python dependencies đã cài và file cần để chạy app, rồi chạy bằng user non-root. Base slim và việc loại build tools khỏi runtime giúp giảm kích thước.

Kết quả từ `docker images` do người học chạy trên PowerShell:

| Image | Image ID | Kích thước |
| --- | --- | --- |
| `agent-develop:latest` | `d22b827173ea` | 1.67 GB |
| `production-agent:latest` | `2ec4cae6268f` | 240 MB |

Quy đổi 1.67 GB thành 1.670 MB theo đơn vị thập phân, image production giảm khoảng **85,6%** so với develop, tính từ kích thước hiển thị đã làm tròn. Image production lấy từ lần chạy Compose của Exercise 2.4.

Người học chạy `curl.exe -i -X POST "http://localhost:8000/ask?question=What%20is%20Docker"`. Kết quả: `HTTP/1.1 200 OK`, `server: uvicorn`, `content-type: application/json`.

### Exercise 2.4 — Compose stack

```mermaid
flowchart LR
    Client -->|HTTP cổng 80| Nginx
    Nginx -->|Proxy agent cổng 8000| Agent
    Redis -->|Health check trước khi khởi động agent| Agent
    Qdrant -->|Health check trước khi khởi động agent| Agent
```

Bốn service cùng mạng `internal`. Agent được truyền `REDIS_URL=redis://redis:6379/0` và `QDRANT_URL=http://qdrant:6333`; Compose đợi hai service healthy trước khi khởi động agent. Nginx chuyển tiếp request đến `agent:8000`. Lệnh `docker compose -p k5-day14-docker -f 02-docker/production/docker-compose.yml config --quiet` đã qua kiểm tra cấu hình. Người học kiểm tra qua Nginx trên cổng 80. `GET http://localhost/health` trả `HTTP/1.1 200 OK`, header `Server: nginx` và JSON có `"status":"ok"`, `"version":"2.0.0"`. `POST http://localhost/ask` với JSON `{"question":"Explain microservices"}` trả `200` và JSON có trường `answer`.

## Part 4 — API Security

### Exercise 4.1 — API key

Bản develop đọc `AGENT_API_KEY` từ môi trường. `POST /ask` gọi dependency `verify_api_key` để kiểm tra header `X-API-Key`. Code trả 401 khi thiếu header và 403 khi key sai. Có thể đổi key bằng cách cập nhật biến môi trường rồi khởi động lại server.

Người học chạy hai lệnh `curl -i` trong Git Bash:

```text
Thiếu X-API-Key → HTTP/1.1 401 Unauthorized
{"detail":"Missing API key. Include header: X-API-Key: <your-key>"}

Có X-API-Key hợp lệ → HTTP/1.1 200 OK
{"question":"Hello","answer":"Agent đang hoạt động tốt! (mock response) Hỏi thêm câu hỏi đi nhé."}
```

### Exercise 4.2 — JWT

Bản production cấp JWT qua `POST /auth/token`. Client gửi JWT qua header `Authorization: Bearer <đã che>` khi gọi endpoint được bảo vệ. Người học dùng token của tài khoản demo student để gọi `POST /ask` với `{"question":"Explain JWT"}`. Kết quả thực tế là `HTTP/1.1 200 OK`, có trường `answer` và `usage.requests_remaining: 9`.

### Exercise 4.3 — Rate limiting

Bản production dùng sliding window 60 giây. Mỗi tài khoản có danh sách timestamp riêng và timestamp cũ được loại trước khi đếm. Tài khoản student có 10 lượt trong cửa sổ. Role admin dùng hạn mức riêng 100 lượt trong 60 giây.

Người học gửi 20 request tới `/ask` bằng token student đã che và nhận HTTP 429. Phản hồi ghi nhận:

```json
{"detail":{"error":"Rate limit exceeded","limit":10,"window_seconds":60,"retry_after_seconds":54}}
```

### Exercise 4.4 — Cost guard

Trong app mẫu, `check_budget` chạy trước khi gọi mock LLM. Sau khi có kết quả, `record_usage` tính chi phí từ số token input/output và giá mỗi 1.000 token. App mẫu lưu bộ đếm trong RAM, trả 402 khi user hết ngân sách ngày và 503 khi hết ngân sách tổng. Rate limiter giới hạn số lượt trong một khoảng thời gian, còn cost guard giới hạn chi phí tích lũy.

Với bài tập ngân sách 10 USD/user/tháng, dùng một key Redis theo user và tháng UTC. Trước khi gọi LLM, kiểm tra và giữ chỗ chi phí ước tính bằng một thao tác nguyên tử để hai worker không cùng duyệt khi số dư chỉ đủ cho một request. Sau khi gọi xong, đối soát khoản giữ chỗ với chi phí thực tế. Mỗi tháng dùng key mới và đặt TTL dọn dữ liệu tháng cũ. Đây là phương án thiết kế cho 4.4.

## AI log

- **Trao đổi:** Nhờ ChatGPT đọc tài liệu Lab 14, đối chiếu luật K5, kiểm tra CP0 và giải thích khi nào cần WSL2. Người học tự chạy Docker trên PowerShell và cung cấp output `Hello from Docker!`.
- **CP1:** Nhờ ChatGPT đọc hai bản app, chạy kiểm tra HTTP local và soạn câu trả lời có dẫn dòng code. AI ghi kết quả từ phản hồi HTTP thật và không sửa mã ví dụ. Phần người học tự kiểm tra lại các nhận xét và kết quả CP1 chưa được ghi nhận.
- **CP2:** Nhờ ChatGPT đọc Dockerfile và Compose, giải thích cache/multi-stage, vẽ sơ đồ và kiểm tra cấu hình. Phiên AI bị từ chối truy cập Docker daemon. Người học tự chạy Docker trên PowerShell và gửi bảng `docker images`. AI dùng số đo đó để tính phần trăm giảm. Người học tự gọi ba request và gửi output HTTP 200 để AI ghi vào báo cáo.
- **CP3, Exercise 4.1:** Nhờ ChatGPT đối chiếu code và viết lệnh Git Bash. Người học tự chạy hai request và gửi phản hồi 401, 200 để ghi vào báo cáo.
- **CP3, Exercise 4.2:** ChatGPT tra endpoint và hướng dẫn lệnh Git Bash. Người học tự lấy JWT, gọi endpoint và gửi phản hồi 200 đã che token.
- **CP3, Exercise 4.3–4.4:** ChatGPT hướng dẫn vòng lặp Git Bash và đọc code rate limiter, cost guard. Người học tự chạy 20 request và gửi phản hồi vượt giới hạn. Phần Redis là thiết kế dựa trên đề bài.
