"""HTTP host for Streamlit and same-origin secure session endpoints."""
import streamlit as st
from skincare.auth_http import routes

import json
import os
import sys
from pathlib import Path

from skincare.search import LOADED_POLICY_HASHES, Search
from skincare.integrity import validate_release
from starlette.responses import JSONResponse
from starlette.routing import Route
from streamlit import config

frozen = validate_release(LOADED_POLICY_HASHES)
identity = {
    "version": frozen["runtime_version"],
    "pid": os.getpid(),
    "port": config.get_option("server.port"),
    "cwd": str(Path.cwd()),
    "python": sys.executable,
    "search": sys.modules[Search.__module__].__file__,
    "model_sha256": frozen["model_sha256"],
    "split_sha256": frozen["manifest_sha256"],
    "params": frozen["params"],
}
print("SKINCARE_RUNTIME " + json.dumps(identity), flush=True)

async def runtime_identity(request):
    return JSONResponse(identity, headers={"Cache-Control": "no-store"})

app = st.App('app.py', routes=[*routes, Route('/_skincare/runtime', runtime_identity)])
