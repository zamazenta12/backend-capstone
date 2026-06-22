import os
import uvicorn
from dotenv import load_dotenv

load_dotenv()

if __name__ == "__main__":
    # Tentukan mode berdasarkan environment variable ENV
    # Development : ENV=development  → reload otomatis aktif, log lebih verbose
    # Production  : ENV=production   → reload nonaktif, performa optimal
    is_development = os.getenv("ENV", "development") == "development"

    print(f"[SERVER] Menjalankan server dalam mode: {'DEVELOPMENT' if is_development else 'PRODUCTION'}")

    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=int(os.getenv("PORT", "8000")),  # Port bisa dikonfigurasi via .env
        reload=is_development,                 # Auto-reload hanya saat development
        log_level="debug" if is_development else "info",
    )
