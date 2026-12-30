"""LoanSense: the API and the website. Run: python -m uvicorn api.main:app"""
import mimetypes
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text

from api import applications, auth, chat, db, risk_demo

WEBSITE = Path(__file__).parents[1] / "web" / "dist"
# The browser may only load files from this site and only talk to this site. If a bad script ever
# got into a page, it could not send a member's data anywhere.
PAGE_HEADERS = {
    "Content-Security-Policy": "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; "
                               "object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
}
# Some Windows computers say that .js is plain text, and then the browser refuses to run it.
mimetypes.add_type("text/javascript", ".js")


@asynccontextmanager
async def lifespan(app):
    db.upgrade()
    yield


class Website(StaticFiles):
    async def get_response(self, path, scope):
        response = await super().get_response(path, scope)
        response.headers.update(PAGE_HEADERS)
        # File names in assets/ change with their content. Always ask again for the page itself.
        response.headers["Cache-Control"] = (
            "public, max-age=31536000, immutable" if path.startswith("assets") else "no-cache")
        return response


app = FastAPI(title="LoanSense AI", lifespan=lifespan)
app.include_router(auth.router)
app.include_router(applications.router)
app.include_router(chat.router)
app.include_router(risk_demo.router)


@app.get("/health")
def health():
    with db.transaction() as conn:
        conn.execute(text("SELECT 1"))
    return {"status": "ok"}


# Last, so that the API routes above come first.
app.mount("/", Website(directory=WEBSITE, html=True), name="website")
