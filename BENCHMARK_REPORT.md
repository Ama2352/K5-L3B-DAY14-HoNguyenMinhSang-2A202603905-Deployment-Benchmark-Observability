# Benchmark & Observability Report — Day 14

> Copy file này thành `BENCHMARK_REPORT.md` trong repo của bạn và điền đầy đủ.
> Mọi con số phải lấy từ report JSON / CSV / screenshot thật, không ước lượng.

**Họ tên:** ...
**Ngày chạy:** ...
**Môi trường:** (vd MacBook M2, Docker Desktop 4 CPU / 8GB RAM)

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

### 4.1 Screenshot

- [ ] Dashboard Grafana khi đang có tải (thấy rõ Golden Signals)
- [ ] Một trace chậm trong Jaeger (thấy span nào chiếm thời gian)
- [ ] Một trace lỗi trong Jaeger (có event `exception`)
- [ ] Trang Alerts của Prometheus với ít nhất 1 alert đang **firing**

### 4.2 Thí nghiệm "phá hệ thống"

| # | Thay đổi | Alert nào firing | Thời gian từ lúc đổi → firing | Panel nào phản ánh rõ nhất |
|---|---|---|---|---|
| A | `MOCK_ERROR_RATE=0.2` | | | |
| B | `MOCK_SLOW_RATE=0.3` | | | |
| C | `LLM_MODEL=mock-llm-large` | | | |
| D | `docker pause` 1 instance | | | |
| E | `AGENT_VERSION=v1` | | | |

**Thí nghiệm E không làm alert nào firing. Bạn sẽ phát hiện loại sự cố này trong production bằng cách nào?**

...

### 4.3 Debug bằng trace

Chọn 1 trace chậm nhất bạn tìm được:

- `trace_id`: ...
- Tổng thời gian: ... ms
- Span chiếm nhiều thời gian nhất: ... (... ms, ...%)
- Dòng log tương ứng (grep theo `trace_id`):

```json

```

---

## 5. Benchmark scaling (production, Locust headless, 100 users, 2 phút)

| Số instance | RPS | p50 (ms) | p95 (ms) | p99 (ms) | Failures |
|---|---|---|---|---|---|
| 1 | | | | | |
| 3 | | | | | |

**Giải thích kết quả:** Scale có cải thiện p95 không? Nút thắt nằm ở đâu?

...

---

## 6. Kết luận

- 3 điều bạn học được về benchmark & observability:
  1. ...
  2. ...
  3. ...
- Nếu đưa agent này lên production thật, bạn sẽ thêm metric / alert nào nữa?

...
