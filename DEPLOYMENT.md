# Deployment Information

## Public URL

https://agent-production-74484654.up.railway.app

## Platform

Railway. Service `agent` deploy từ `06-lab-complete/` bằng Dockerfile. Service Redis nằm cùng project.

## Environment Variables Set

Các biến cấu hình trên service `agent`: `REDIS_URL` tham chiếu Redis trong project, `AGENT_API_KEY` lưu riêng trên Railway, `ENVIRONMENT=production`. App đọc cổng từ `PORT`. Deploy log xác nhận Uvicorn nghe ở `0.0.0.0:8080`. Domain public dùng Target Port `8080`.

## Test Commands

Chạy trong Git Bash. Nhập API key khi terminal hỏi. Lệnh chỉ in mã HTTP.

```bash
BASE='https://agent-production-74484654.up.railway.app'
read -rsp 'API key: ' AGENT_API_KEY; echo

curl -sS -o /dev/null -w '%{http_code}\n' "$BASE/health"
curl -sS -o /dev/null -w '%{http_code}\n' "$BASE/ready"
curl -sS -o /dev/null -w '%{http_code}\n' "$BASE/ask" \
  -H 'Content-Type: application/json' -d '{"question":"Hello"}'
curl -sS -o /dev/null -w '%{http_code}\n' "$BASE/ask" \
  -H 'Content-Type: application/json' -H "X-API-Key: $AGENT_API_KEY" \
  -d '{"question":"Hello"}'

unset AGENT_API_KEY
```

Mã mong đợi theo thứ tự là 200, 200, 401, 200. Hai bài kiểm tra GET đã qua sau khi chỉnh Target Port thành 8080. `/health` trả HTTP 200 với `{"status":"ok"}` và `/ready` trả HTTP 200 với `{"status":"ready"}`. `POST /ask` trả HTTP 401 khi thiếu key và HTTP 200 khi có key hợp lệ.

## Screenshots

- [Dashboard Railway](screenshots/dashboard.png)
- [Deployment đang chạy](screenshots/running.png)
- [Bốn mã HTTP từ URL public](screenshots/test.png)
