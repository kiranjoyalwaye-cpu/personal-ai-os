# SPDX-FileCopyrightText: 2026 Kiran Joy Pynadath and contributors
# SPDX-License-Identifier: MIT
"""Explicit, opt-in stateless model calls; no tool execution."""
from __future__ import annotations
import json
import os
import urllib.request
import urllib.parse
import urllib.error

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise urllib.error.HTTPError(req.full_url,code,"Redirect denied",headers,fp)

class Model:
    def __init__(self):
        endpoint = os.environ.get("PAIOS_MODEL_ENDPOINT")
        self.key = os.environ.get("PAIOS_MODEL_API_KEY") if endpoint else os.environ.get("OPENAI_API_KEY")
        self.endpoint = endpoint or ("https://api.openai.com/v1/chat/completions" if self.key else None)
        self.name = os.environ.get("PAIOS_MODEL_NAME","gpt-4o-mini")
    @property
    def configured(self):
        return bool(self.endpoint)
    def complete(self, role, payload, *, json_response=False, timeout_seconds=60):
        if not self.configured:
            raise ValueError("No model configured")
        url = urllib.parse.urlsplit(self.endpoint)
        if url.scheme not in ("https","http") or not url.hostname or url.username or url.password:
            raise ValueError("Invalid model endpoint")
        if url.scheme=="http" and url.hostname not in ("127.0.0.1","localhost","::1"):
            raise ValueError("Non-loopback model endpoints must use HTTPS")
        headers={"Content-Type":"application/json","Accept":"application/json"}
        if self.key:
            headers["Authorization"]="Bearer "+self.key
        messages=[{"role":"system","content":role},
                  {"role":"user","content":json.dumps(payload,ensure_ascii=False)}]
        body={"model":self.name,"messages":messages,"temperature":0.2}
        if json_response:
            body["response_format"]={"type":"json_object"}
        req=urllib.request.Request(self.endpoint,data=json.dumps(body).encode(),headers=headers,method="POST")
        try:
            with urllib.request.build_opener(NoRedirect()).open(req,timeout=max(0.1, min(60, timeout_seconds))) as response:
                data=response.read(2_000_001)
            if len(data)>2_000_000:
                raise ValueError("Model response exceeds size limit")
            content=json.loads(data)["choices"][0]["message"]["content"]
            if not isinstance(content,str) or not content.strip():
                raise ValueError("Empty model response")
            return json.loads(content) if json_response else content
        except urllib.error.HTTPError as e:
            raise ValueError(f"Model request failed (HTTP {e.code})") from None
        except (TimeoutError, urllib.error.URLError):
            raise ValueError("Unable to reach model endpoint or request timed out") from None
        except (KeyError,IndexError,TypeError,json.JSONDecodeError):
            raise ValueError("Invalid model response") from None
