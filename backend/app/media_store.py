import hashlib
import os
from io import BytesIO
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Annotated

from fastapi import Depends, HTTPException, Request
from fastapi.responses import FileResponse
from PIL import Image


class MediaStore:
    def __init__(self, root: Path):
        self.root = root.resolve()

    def resolve(self, relative):
        path = (self.root / relative).resolve()
        if not path.is_relative_to(self.root):
            raise ValueError("Invalid media path")
        return path

    def write(self, relative, content):
        target = self.resolve(relative)
        if target.is_file() and target.read_bytes() == content:
            return
        target.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(dir=target.parent, delete=False) as temp:
            temp_path = Path(temp.name)
            try:
                temp.write(content)
                temp.flush()
                os.fsync(temp.fileno())
                temp.close()
                os.replace(temp_path, target)
            finally:
                temp.close()
                temp_path.unlink(missing_ok=True)

    def save(self, content: bytes, *, item_photo: bool):
        digest = hashlib.sha256(content).hexdigest()
        folder = "items" if item_photo else "evidence"
        path = f"{folder}/{digest}.jpg"
        self.write(path, content)
        thumbnail = None
        if item_photo:
            thumbnail = f"thumbnails/{digest}.jpg"
            with Image.open(BytesIO(content)) as image:
                image.thumbnail((400, 400))
                output = BytesIO()
                image.convert("RGB").save(output, "JPEG", quality=78, optimize=True)
            self.write(thumbnail, output.getvalue())
        return dict(path=path, thumbnail_path=thumbnail, mime="image/jpeg", size=len(content), sha256=digest)

    def response(self, media, message, *, thumbnail=False):
        if media is not None:
            try:
                path = self.resolve((media.thumbnail_path if thumbnail else None) or media.path)
                if path.is_file():
                    return FileResponse(path, media_type=media.mime, headers={"Cache-Control": "private, no-store"})
            except (OSError, ValueError):
                pass
        raise HTTPException(404, message)


def media_store(request: Request):
    return MediaStore(request.app.state.settings.media_dir)


Store = Annotated[MediaStore, Depends(media_store)]
