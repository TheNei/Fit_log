"""Serve the production build on the private FitLog listener."""
from pathlib import Path
from fastapi.staticfiles import StaticFiles
import backend

backend.ORIGINS={'http://localhost:18080'}
app=backend.app
app.mount('/', StaticFiles(directory=Path(__file__).parent/'dist', html=True), name='dashboard')

