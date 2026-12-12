@echo off
echo.
echo Open on this PC:  http://localhost:8501
echo Open on phone/tablet (same Wi-Fi): http://YOUR-PC-IP:8501   (find IP with: ipconfig)
echo.
.venv\Scripts\python.exe -m streamlit run app/app.py --server.address 0.0.0.0
