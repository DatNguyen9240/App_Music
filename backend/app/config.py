from pathlib import Path
from pydantic import BaseModel


class Settings(BaseModel):
    base_dir: Path = Path(__file__).resolve().parents[2]
    registry_path: Path = base_dir / "registry" / "manifest.json"
    projects_dir: Path = base_dir / "projects"
    ffmpeg_bin: str = "ffmpeg"
    use_gpu: bool = True


settings = Settings()
settings.projects_dir.mkdir(parents=True, exist_ok=True)
