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

## Part 3 — Cloud Deployment

### Exercise 3.1 — Railway

Agent Part 6 được upload từ `06-lab-complete/` lên service riêng trong project có Redis. URL public là https://agent-production-74484654.up.railway.app. Lần thử đầu trả HTTP 502. Sau khi đối chiếu cổng Uvicorn trong deploy logs và chỉnh Target Port thành 8080, cả health và readiness trả HTTP 200. `POST /ask` trả 401 khi thiếu key và 200 khi có key hợp lệ. Xem [DEPLOYMENT.md](DEPLOYMENT.md) để chạy lại bốn bài kiểm tra CP6.

### Exercise 3.2 — So sánh cấu hình

Mẫu `railway.toml` ở Part 3 dùng Nixpacks, cấu hình lệnh Uvicorn, health check và chính sách restart cho service. Mẫu `render.yaml` mô tả cả web service Python và Redis trong cùng Blueprint. Nó khai báo lệnh build/start, region, plan và cách cấp secret qua dashboard hoặc tạo tự động. Cả hai mẫu đặt health check ở `/health` và truyền cổng qua `PORT`. Bản CP5 dùng Dockerfile để đóng gói app, nên `06-lab-complete/railway.toml` chọn builder Dockerfile và giữ lệnh Uvicorn trong image.

### Exercise 3.3 — Cloud Run

1. Cloud Build cài dependencies và chạy pytest trong bước test.
2. Sau bước test, pipeline build image, gắn tag commit và `latest`, rồi push lên registry.
3. Bước deploy đưa image theo tag commit lên Cloud Run và truyền secret từ Secret Manager.
4. `service.yaml` mô tả cổng 8000, scaling 1–10 instance, `/health` cho liveness và `/ready` cho startup probe.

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

## Part 5 — Scaling & Reliability

### Exercise 5.1 — Health và readiness

Người học chạy bản develop và kiểm tra qua Git Bash. `GET /health` trả `HTTP/1.1 200 OK`, `status: ok`, uptime 21,9 giây và mức dùng bộ nhớ 86,7%. `GET /ready` trả `HTTP/1.1 200 OK` với `{"ready":true,"in_flight_requests":1}`. Liveness cho biết tiến trình còn hoạt động. Readiness cho biết có thể chuyển traffic đến app. Bộ đếm 1 có thể bao gồm chính request kiểm tra readiness vì middleware đếm request đang xử lý.

### Exercise 5.2 — Graceful shutdown

Người học bấm Ctrl+C trên Windows. Log ghi `Shutting down`, `Graceful shutdown initiated...`, `Shutdown complete`, `Application shutdown complete.` và `Finished server process [10740]`. Dòng cuối ghi `Received signal 2` (SIGINT). Lần thử này xác nhận lifecycle shutdown chạy đến hết. Bài thử SIGTERM khi request còn đang xử lý chưa được thực hiện.

### Exercise 5.3 — Session dùng chung qua Redis

Trong bản production, `save_session` và `load_session` ghi và đọc JSON qua key `session:<session_id>` trong Redis. Client gửi lại ID ở lượt sau. Các replica dùng cùng Redis nên đều đọc được lịch sử đó. Nếu lưu trong RAM, mỗi replica chỉ thấy dữ liệu của chính nó và mất dữ liệu khi tiến trình khởi động lại.

### Exercise 5.4–5.5 — Scale và kiểm tra stateless

Người học chạy `docker compose -p k5-day14-scaling up -d --build --scale agent=3` và `python test_stateless.py` trong thư mục production. Script gửi cùng một session qua Nginx ở cổng 8080. Output ghi nhận:

| Request | Instance |
| --- | --- |
| 1 | `instance-a58761` |
| 2 | `instance-21d4bb` |
| 3 | `instance-25ea32` |
| 4 | `instance-a58761` |
| 5 | `instance-21d4bb` |

Script đọc được **10 tin nhắn** (5 câu hỏi, 5 câu trả lời) và in `Session history preserved across all instances via Redis!`. Kết quả xác nhận Nginx phân phối request tới cả 3 replica và cả ba replica dùng chung lịch sử qua Redis. Script kiểm tra luân chuyển giữa các replica đang chạy.

## Part 6 — Final Project

### Checklist Deliverable — lần chạy đầy đủ

```text
✅ Dockerfile (multi-stage, < 500 MB)
✅ docker-compose.yml (agent + redis)
✅ .dockerignore
✅ Health check endpoint (GET /health)
✅ Readiness endpoint (GET /ready)
✅ API Key authentication
✅ Rate limiting
✅ Cost guard
✅ Config từ environment variables
✅ Structured logging
✅ Graceful shutdown
✅ Public URL ready (Railway / Render config)
Result: 12/12 tiêu chí đạt · 41/41 checks passed
PASS 12/12 — PRODUCTION READY! Deploy nào!
```

Trong lần chạy PowerShell trước đó, người học dùng Docker 28.0.4 và Redis thật. Image đo được **63 MB**. Rate limiter trả 429 sau 5 request thành công và vẫn trả 429 sau khi restart agent. Cost guard trả 402. Docker stop hoàn tất với exit code 0 trong **0,9 giây**. Script bỏ qua bài gửi SIGTERM khi request đang chạy trên Windows. Lần chạy đầy đủ sau đó đạt 12/12 tiêu chí, bao gồm graceful shutdown.

## AI log

- **Trao đổi:** Nhờ ChatGPT đọc tài liệu Lab 14, đối chiếu luật K5, kiểm tra CP0 và giải thích khi nào cần WSL2. Người học tự chạy Docker trên PowerShell và cung cấp output `Hello from Docker!`.
- **CP1:** Nhờ ChatGPT đọc hai bản app, chạy kiểm tra HTTP local và soạn câu trả lời có dẫn dòng code. AI ghi kết quả từ phản hồi HTTP thật và không sửa mã ví dụ. Phần người học tự kiểm tra lại các nhận xét và kết quả CP1 chưa được ghi nhận.
- **CP2:** Nhờ ChatGPT đọc Dockerfile và Compose, giải thích cache/multi-stage, vẽ sơ đồ và kiểm tra cấu hình. Phiên AI bị từ chối truy cập Docker daemon. Người học tự chạy Docker trên PowerShell và gửi bảng `docker images`. AI dùng số đo đó để tính phần trăm giảm. Người học tự gọi ba request và gửi output HTTP 200 để AI ghi vào báo cáo.
- **CP3, Exercise 4.1:** Nhờ ChatGPT đối chiếu code và viết lệnh Git Bash. Người học tự chạy hai request và gửi phản hồi 401, 200 để ghi vào báo cáo.
- **CP3, Exercise 4.2:** ChatGPT tra endpoint và hướng dẫn lệnh Git Bash. Người học tự lấy JWT, gọi endpoint và gửi phản hồi 200 đã che token.
- **CP3, Exercise 4.3–4.4:** ChatGPT hướng dẫn vòng lặp Git Bash và đọc code rate limiter, cost guard. Người học tự chạy 20 request và gửi phản hồi vượt giới hạn. Phần Redis là thiết kế dựa trên đề bài.
- **CP4, Exercise 5.1:** ChatGPT đối chiếu endpoint và hướng dẫn lệnh Git Bash. Người học tự gọi hai endpoint, gửi hai phản hồi 200 để ghi và giải thích trong báo cáo.
- **CP4, Exercise 5.2:** ChatGPT hướng dẫn kiểm tra bằng Ctrl+C. Người học tự dừng Uvicorn và gửi log shutdown để ghi vào báo cáo.
- **CP4, Exercise 5.3–5.5:** ChatGPT giải thích session trong Redis và hướng dẫn chạy stack, test. Người học tự chạy 3 replica và gửi output của 5 request cùng lịch sử 10 tin nhắn.
- **CP5, cấu hình:** ChatGPT hướng dẫn đọc sáu biến môi trường. Người học sửa Settings, ChatGPT dọn TODO, bổ sung .env.example và chạy kiểm tra tĩnh. Người học có thể chạy lại cùng lệnh để đối chiếu.
- **CP5, probes và logging:** ChatGPT thêm health, readiness kiểm Redis và log JSON. Kiểm tra tĩnh nhận đủ ba thay đổi. TestClient xác nhận health 200 và ready 503 khi Redis mất kết nối.
- **CP5, xác thực:** ChatGPT thêm kiểm tra X-API-Key vào POST /ask. TestClient xác nhận thiếu key 401, sai key 401 và đúng key 200.
- **CP5, hoàn thiện agent:** ChatGPT thêm rate limiter Redis, cost guard theo ngày, lifecycle shutdown, Dockerfile multi-stage, Compose và cấu hình Railway. Script chấm nguyên bản đạt 26/26 kiểm tra tĩnh. TestClient với Redis giả lập và kết quả limiter giả lập xác nhận hành vi HTTP, gồm 402 và 429. Docker/WSL bị từ chối quyền trong phiên AI, nên cần kết quả chấm đầy đủ từ máy người học.
- **CP5, chạy script đầy đủ trên Windows:** Người học tự chạy script chấm và gửi output 11/12, 40/40 checks. ChatGPT ghi lại kết quả thực tế và mục SIGTERM còn thiếu.
- **CP5, xác minh cuối:** Người học tự chạy lại script chấm và gửi kết quả PASS 12/12, 41/41 checks. ChatGPT cập nhật checklist từ kết quả đó.
- **CP6:** ChatGPT hướng dẫn tạo Redis và agent trên Railway, viết lệnh kiểm tra, đối chiếu cấu hình Railway/Render và pipeline Cloud Run. Người học tự deploy và gửi kết quả HTTP 502. ChatGPT ghi trạng thái và chuẩn bị lệnh xác minh lại.
- **CP6, xác minh cổng:** Người học gửi deploy logs cho thấy Uvicorn nghe cổng 8080. ChatGPT đối chiếu với cổng public, người học chỉnh Target Port và tự gọi health/readiness thành công.
- **CP6, xác minh API public:** Người học tự gửi hai yêu cầu POST /ask, giữ kín key và cung cấp mã 401, 200. ChatGPT cập nhật kết quả trong hồ sơ deploy.
- **CP7, Exercise 7.1:** ChatGPT thêm histogram độ dài câu hỏi trong app develop và chuẩn bị mẫu báo cáo. Phiên AI thiếu prometheus_client nên phép thử runtime cần chạy sau khi người học cài requirements.
- **CP7, kiểm tra metrics:** Người học tự chạy v2 ở cổng 18002, gọi health và ask, rồi gửi hai dòng histogram. ChatGPT ghi lại bằng chứng trong BENCHMARK_REPORT.md.
- **CP7, Exercise 7.3:** Người học chạy eval v1/v2 và gửi kết quả. ChatGPT đọc missing_keywords, bổ sung mục JWT và HPA vào KNOWLEDGE_BASE, giữ nguyên bộ eval. Người học sẽ khởi động lại v2 và chạy quality gate 100%.
- **CP7, xác minh cuối:** Người học khởi động lại v2, chạy eval với min-accuracy 1.0 và baseline v2. Kết quả 23/23, 0 regression. ChatGPT đối chiếu JSON và cập nhật báo cáo.
- **CP8, khởi động stack:** Người học chạy Compose và gửi trạng thái agent restart. ChatGPT phát hiện Dockerfile đặt home khác thư mục cài Python packages, chỉnh home agent thành /home/agent và kiểm tra Compose config. Docker daemon từ chối truy cập trong phiên AI, nên chưa có số đo CP8.
- **CP8, xác minh Dockerfile:** Người học cung cấp log ModuleNotFoundError của Uvicorn. ChatGPT chuyển cách cài dependencies sang venv /opt/venv. Người học rebuild và xác nhận GET /health qua Nginx trả 200.
- **CP8, benchmark và observability:** Người học chạy Locust 1 và 3 replica, chụp Grafana, hai trace Jaeger, hai alert cùng firing và lấy log theo trace_id. ChatGPT đối chiếu CSV, ảnh, log và truy vấn Prometheus, rồi hoàn thiện BENCHMARK_REPORT.md. Thời gian alert được tính từ lúc process agent khởi động lại.
