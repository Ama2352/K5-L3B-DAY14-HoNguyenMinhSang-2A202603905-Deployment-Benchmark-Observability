# Benchmark & Observability Report — Day 14

**Họ tên và MSSV:** Ho Nguyen Minh Sang — 2A202603905
**Ngày chạy:** 26/11/2026
**Môi trường:** Windows, Python trong .venv cho benchmark local; Docker Desktop, Docker Compose và Locust headless cho benchmark scaling.

---

## 1. SLO của agent

| SLI | SLO | Lý do chọn ngưỡng này |
|---|---|---|
| p95 latency `/ask` | ≤ 500 ms | Giới hạn độ trễ của phần lớn request theo ngưỡng load test. |
| Error rate `/ask` | ≤ 2% | Giới hạn tỷ lệ request lỗi theo ngưỡng load test. |
| Accuracy trên golden dataset | ≥ 85% trong CI | Chặn merge nếu chất lượng giảm dưới ngưỡng; lần xác minh cuối của lab yêu cầu 100%. |

---

### Exercise 7.1 — Kiểm tra metrics

V2 chạy ở cổng 18002 vì cổng 8002 trên máy đang được Valhalla dùng. `GET /health` xác nhận `agent_version=v2`. `POST /ask` với câu `Hello` trả HTTP 200. Sau request đầu tiên, histogram ghi `agent_question_length_chars_count 1.0` và `agent_question_length_chars_sum 5.0`.

- Counter `http_requests_total` đếm request tích lũy theo method, route và status.
- Gauge `agent_in_flight_requests` đo số request đang xử lý, có thể tăng và giảm.
- Histogram `agent_question_length_chars` ghi phân bố độ dài câu hỏi theo bucket và xuất thêm count, sum.
- Middleware dùng route template và gom URL lạ vào `unmatched`. Nếu dùng nguyên URL làm label, mỗi path lạ có thể tạo time series riêng và tăng bộ nhớ Prometheus cần dùng.

## 2. Benchmark hiệu năng (develop, `load_test.py`)

### 2.1 Concurrency vs latency (agent v2)

| Concurrency | RPS | p50 (ms) | p95 (ms) | p99 (ms) | Error rate | SLO |
|---|---|---|---|---|---|---|
| 1 | 4.16 | 205.5 | 238.7 | 1706.1 | 1.00% | PASS |
| 10 | 37.48 | 199.7 | 236.7 | 1682.1 | 0.00% | PASS |
| 50 | 103.89 | 221.3 | 472.1 | 1699.1 | 1.33% | PASS |
| 100 | 55.18 | 412.7 | 3343.0 | 3583.4 | 1.33% | FAIL (p95) |

**Nhận xét:** RPS có tăng tuyến tính theo concurrency không? Vì sao?

Throughput tăng từ 4.16 lên 37.48 rồi 103.89 req/s ở concurrency 1, 10 và 50. Khi lên 100, throughput giảm còn 55.18 req/s và p95 tăng từ 472.1 lên 3343.0 ms. Kết quả cho thấy dấu hiệu quá tải trong lần chạy này. Concurrency 50 là mức cao nhất trong bốn mức đo còn đạt cả hai SLO; concurrency 100 chỉ đạt SLO error rate (1.33%).

### 2.2 Tail latency

| `MOCK_SLOW_RATE` | avg (ms) | p95 (ms) | p99 (ms) |
|---|---|---|---|
| 0 | 207.3 | 265.5 | 284.8 |
| 0.03 (mặc định) | 243.1 | 246.6 | 1717.6 |
| 0.1 | 394.9 | 1719.4 | 1734.5 |

**Nhận xét:** Chỉ số nào nhạy nhất với request chậm? Vì sao SLO không nên đặt theo average?

Từ 0% lên 3%, p99 tăng từ 284.8 lên 1717.6 ms trong khi p95 vẫn dưới 500 ms. Ở 10%, request chậm xuất hiện đủ thường xuyên để p95 tăng lên 1719.4 ms và vi phạm SLO, dù avg chỉ là 394.9 ms. Percentile phản ánh phần request chậm mà số trung bình dễ che khuất.

---

## 3. Benchmark chất lượng (develop, `eval/run_eval.py`)

| Chỉ số | Agent v1 | Agent v2 | Agent v2 (sau khi sửa KB) |
|---|---|---|---|
| Accuracy | 4.3% (1/23) | 91.3% (21/23) | 100.0% (23/23) |
| Avg tokens / câu | 57.1 | 109.3 | 113.1 |
| Tổng cost (USD) | 0.000405 | 0.000764 | 0.000786 |
| Cost / câu đúng (USD) | 0.00040455 | 0.00003639 | 0.00003417 |
| Quality gate | FAIL | PASS | PASS (100%, 0 regression) |

**Những câu v2 trả lời sai ban đầu và cách bạn sửa:**

| ID | Keyword bị thiếu | Bạn đã sửa gì |
|---|---|---|
| security-02 | token, hết hạn, chữ ký | Thêm mục giải thích JWT và phân biệt với API key. |
| scaling-03 | CPU, memory, custom metrics | Thêm mục giải thích các chỉ số Kubernetes HPA dùng để scale. |

**Nhận xét về trade-off chất lượng / chi phí / latency giữa v1 và v2:**

V2 cải thiện 20 câu và không có regression so với v1. Tra cứu làm số token trung bình tăng từ 57.1 lên 109.3, p95 tăng từ 186.8 lên 228.7 ms và tổng chi phí tăng từ 0.000405 lên 0.000764 USD. Chi phí trên mỗi câu đúng giảm từ 0.00040455 xuống 0.00003639 USD vì số câu đúng tăng từ 1 lên 21.

---

Sau khi bổ sung JWT và HPA, v2 đạt 23/23 với 0 regression, p95 235.9 ms và chi phí trên mỗi câu đúng 0.00003417 USD. Hai câu sửa đều chuyển từ sai sang đúng.

**Quality gate trong CI.** Khởi động agent v2 với `MOCK_ERROR_RATE=0` rồi chạy `python eval/run_eval.py --min-accuracy 0.85` với URL của runner. Thêm `--baseline` khi có report của bản chuẩn. Script trả exit code 1 nếu accuracy dưới ngưỡng hoặc có regression so với baseline. Đặt job này là required check để PR chỉ merge khi job thành công.

## 4. Observability stack (production)

Sau khi đóng gói dependencies trong /opt/venv và rebuild agent, người học gọi GET http://localhost:8080/health qua Nginx và nhận HTTP 200, status ok, agent_version v2.

### 4.1 Screenshot

- [x] Dashboard Grafana khi đang có tải (thấy rõ Golden Signals)
- [x] Một trace chậm trong Jaeger (thấy span nào chiếm thời gian)
- [x] Một trace lỗi trong Jaeger (có event `exception`)
- [x] Trang Alerts của Prometheus với ít nhất 2 alert cùng **firing**

[Ảnh Grafana khi có tải](screenshots/grafana-dashboard.png). Ảnh ghi 12.5 req/s, error rate 0.72%, p95 289.03 ms và 1 request đang xử lý. Truy vấn Prometheus sau khi chụp cho avg khoảng 222.74 ms trong cửa sổ một phút tại thời điểm truy vấn. Biểu đồ latency cho thấy p99 tăng mạnh ở các đợt tải, còn avg và p95 thấp hơn đáng kể.

Grafana hiển thị 2 target agent đang up và hai series theo instance. Hai đường gần chồng nhau trong đợt tải trước, khoảng 30 req/s mỗi instance. Đây là số target thấy trong ảnh, khác với số replica cấu hình cho lượt benchmark 3 replica. Ở đợt tải rõ nhất trong ảnh, đường output tokens/s cao hơn input tokens/s. Retrieval có thể làm tăng input token vì thêm context, nhưng hướng chênh lệch thực tế còn phụ thuộc độ dài câu trả lời và loại request.

Gọi `http://localhost:8080/metrics` trả HTTP 404. Nginx chặn đường dẫn này ở cổng public; Prometheus scrape trực tiếp từng agent trong mạng Docker.

### 4.2 Thí nghiệm "phá hệ thống"

| # | Thay đổi | Alert nào firing | Thời gian từ lúc đổi → firing | Panel nào phản ánh rõ nhất |
|---|---|---|---|---|
| A | `MOCK_ERROR_RATE=0.2` | AgentHighErrorRate | Khoảng 90 giây sau khi process agent khởi động lại | Error rate |
| B | `MOCK_SLOW_RATE=0.3` | AgentHighLatencyP95 | Khoảng 145 giây sau khi process agent khởi động lại | Latency p95 |
| C | `LLM_MODEL=mock-llm-large` | Chưa chạy | — | — |
| D | `docker pause` 1 instance | Chưa chạy | — | — |
| E | `AGENT_VERSION=v1` | Phân tích bên dưới | — | — |

[Ảnh hai alert cùng firing](screenshots/prometheus-alert-firing.png). Hai cấu hình được bật trong cùng lượt có tải. Lấy mốc tham chiếu từ `process_start_time_seconds` của ba replica sau khi đổi cấu hình (~15:10:32 UTC). Prometheus ghi `activeAt` là 15:11:02 UTC cho error rate và 15:10:57 UTC cho p95; sau khoảng `for` 60 giây và 120 giây, thời điểm firing tương ứng là ~15:12:02 và ~15:12:57 UTC. Kiểm tra thêm bằng chuỗi lịch sử `ALERTS{alertstate="firing"}` với bước 5 giây. Thời gian trong bảng tính từ lúc tiến trình khởi động lại; thời điểm gõ lệnh Compose chưa có trong bằng chứng.

**Thí nghiệm E không làm alert nào firing. Bạn sẽ phát hiện loại sự cố này trong production bằng cách nào?**

Các alert hiện tại theo dõi tốc độ, lỗi HTTP, khả năng scrape và chi phí. Sau khi chuyển sang v1, câu trả lời có thể sai mà HTTP vẫn 200. Chạy eval định kỳ trên bộ câu hỏi chuẩn, theo dõi accuracy theo phiên bản và cảnh báo khi accuracy hay số câu regression vượt ngưỡng.

### 4.3 Debug bằng trace

Chọn 1 trace chậm nhất bạn tìm được:

- `trace_id`: `c1e0b0c23808694fd876c5cecf9071e9`
- Tổng thời gian: khoảng 2.1 s, HTTP 200.
- Span xử lý dài nhất: `chat mock-llm-small`, khoảng 2.1 s theo số làm tròn trên Jaeger. `agent.retrieve_context` mất 21.4 ms. [Ảnh trace chậm](screenshots/jaeger-slow-trace.png).
- Dòng log tương ứng (grep theo `trace_id`):

```json
{"ts":"2026-11-26T15:06:24.231343+00:00","level":"INFO","service":"observable-agent","instance":"c2818379b851","event":"llm_call","trace_id":"c1e0b0c23808694fd876c5cecf9071e9","span_id":"b35fdc598b9590eb","request_id":"de6e8f403d49","model":"mock-llm-small","agent_version":"v2","input_tokens":72,"output_tokens":40,"cost_usd":3.5e-05,"llm_ms":1671.8}
{"ts":"2026-11-26T15:06:24.234184+00:00","level":"INFO","service":"observable-agent","instance":"c2818379b851","event":"http_request","trace_id":"c1e0b0c23808694fd876c5cecf9071e9","span_id":"b35fdc598b9590eb","request_id":"de6e8f403d49","method":"POST","route":"/ask","status":200,"ms":1697.6}
```

Jaeger hiển thị khoảng 2.1 s cho trace và span chat. Log ứng dụng cùng trace ghi 1697.6 ms cho HTTP request và 1671.8 ms cho LLM, khoảng 98.5% thời gian theo hai bộ đếm trong log. Các nguồn có số đo khác nhau; cả hai cho thấy phần gọi LLM chiếm phần lớn thời gian.


---

**Trace lỗi và log tương ứng**

- `trace_id`: `649b527ba69350468dfaca16f6f8e388`
- `POST /ask` trả HTTP 503, tổng khoảng 906 ms. Span `chat mock-llm-small` mất 829 ms, có `error.type=upstream_unavailable` và event `exception` với thông báo `Upstream LLM error: 503 Service Unavailable (mock)`. [Ảnh trace lỗi](screenshots/jaeger-error-trace.png).
- Log JSON của ứng dụng với cùng `trace_id` và `request_id`:

```json
{"ts":"2026-11-26T15:13:45.522539+00:00","level":"INFO","service":"observable-agent","instance":"a56fdc309579","event":"llm_error","trace_id":"649b527ba69350468dfaca16f6f8e388","span_id":"d5062f8c19f8e856","request_id":"fd2c31e10503","error":"Upstream LLM error: 503 Service Unavailable (mock)"}
{"ts":"2026-11-26T15:13:45.523111+00:00","level":"INFO","service":"observable-agent","instance":"a56fdc309579","event":"http_request","trace_id":"649b527ba69350468dfaca16f6f8e388","span_id":"d5062f8c19f8e856","request_id":"fd2c31e10503","method":"POST","route":"/ask","status":503,"ms":905.5}
```

Log middleware ghi 905.5 ms, phù hợp với 906 ms được làm tròn trên Jaeger.

## 5. Benchmark scaling (production, Locust headless, 100 users, 2 phút)

| Số instance | RPS | p50 (ms) | p95 (ms) | p99 (ms) | Failures |
|---|---|---|---|---|---|
| 1 | 65.64 | 190 | 230 | 1700 | 69 / 7842 |
| 3 | 65.64 | 190 | 230 | 1700 | 66 / 7846 |

Bảng dùng dòng Aggregated của Locust, gồm cả POST /ask và GET /health.

**Giải thích kết quả:** Scale có cải thiện p95 không? Nút thắt nằm ở đâu?

Với 100 user, throughput tổng hợp giữ ở 65.64 req/s, p95 giữ ở 230 ms và p99 giữ ở 1700 ms. Tỷ lệ lỗi giảm nhẹ từ 0.88% xuống 0.84%, với các lỗi đều là HTTP 503 ở POST /ask. Tách riêng /ask, p95 là 230 ms với 1 replica và 240 ms với 3 replica. Ở mức tải này việc thêm replica chưa cải thiện latency. Kết quả phù hợp với giả thuyết rằng thời gian chờ giả lập của LLM và nhịp gửi request của Locust chi phối; trace chậm ở mục 4.3 cho thấy LLM chiếm phần lớn thời gian của request đó.

---

## 6. Kết luận

1. Median và trung bình dễ che độ trễ của nhóm request chậm. Ở lượt 3% slow, p95 là 246.6 ms nhưng p99 là 1717.6 ms.
2. Benchmark chất lượng bổ sung thông tin mà HTTP status và latency không thể hiện. V2 sau sửa đạt 23/23, với chi phí mỗi câu đúng thấp hơn v1 dù tổng chi phí tăng.
3. Metrics giúp nhận ra xu hướng theo thời gian. Trace chỉ ra đoạn chiếm thời gian trong từng request, còn log khớp `trace_id` cho biết request thực sự thành công hay lỗi.

Nếu đưa agent lên production, thêm SLI lỗi 502/504 ở Nginx và synthetic check cho public endpoint. Với chất lượng câu trả lời, theo dõi accuracy và regression từ eval định kỳ theo phiên bản agent.
