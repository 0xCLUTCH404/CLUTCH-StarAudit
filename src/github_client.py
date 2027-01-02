"""Read-only GitHub data client with fixed destination and bounded requests."""
import json, os, re
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from analysis_engine import analyze

class AuditError(Exception):
    pass

class AccessDenied(AuditError):
    pass

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

def repository_name(value):
    value=value.strip().removeprefix("https://github.com/").rstrip("/").removesuffix(".git")
    if len(value)>150 or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9-]{0,38}/[A-Za-z0-9_.-]{1,100}",value) or value.split("/")[1] in (".",".."):
        raise AuditError("Enter a GitHub owner/repository or standard GitHub repository URL.")
    return value

class GitHub:
    def __init__(self, token=None):
        if token is not None and (not isinstance(token,str) or len(token)>512 or (token and not re.fullmatch(r"[A-Za-z0-9_]+",token))):
            raise AuditError("Invalid token format. Paste the GitHub token only.")
        self.token=(token or os.environ.get("STARAUDIT_GITHUB_TOKEN","")).strip()
        self.opener=build_opener(NoRedirect())
        self.remaining=None
    def get(self,path,star=False):
        if self.remaining == 0: raise AuditError("GitHub rate limit exhausted. Try again after reset.")
        headers={"User-Agent":"CLUTCH-StarAudit/1.1", "Accept":"application/vnd.github.star+json" if star else "application/vnd.github+json"}
        if self.token: headers["Authorization"]="Bearer "+self.token
        try:
            with self.opener.open(Request("https://api.github.com"+path,headers=headers),timeout=15) as resp:
                remain=resp.headers.get("X-RateLimit-Remaining")
                if remain and remain.isdigit(): self.remaining=int(remain)
                data=resp.read(5_000_001)
                if len(data)>5_000_000: raise AuditError("GitHub response exceeds the safe size limit.")
                return json.loads(data)
        except HTTPError as exc:
            if exc.code in (403,404):
                if exc.headers.get("X-RateLimit-Remaining")=="0" or exc.headers.get("Retry-After"): raise AuditError("GitHub rate limit reached. Try again after reset.") from None
                raise AccessDenied("GitHub denied access or the repository does not exist. Check the repository and token permissions.") from None
            if exc.code==401: raise AuditError("GitHub token was rejected.") from None
            if exc.code==429: raise AuditError("GitHub rate limit reached. Try again later.") from None
            raise AuditError(f"GitHub returned HTTP {exc.code}.") from None
        except (URLError,TimeoutError,OSError) as exc:
            raise AuditError("Cannot reach GitHub. Check your internet connection.") from None
        except (ValueError,UnicodeError):
            raise AuditError("GitHub returned an unreadable response.") from None

    def audit(self,repo,limit,profiles):
        repo=repository_name(repo)
        if limit not in (100,200,500) or profiles not in (0,10,25): raise AuditError("Invalid sample limit.")
        base="/repos/"+repo
        metadata=self.get(base)
        if not isinstance(metadata,dict): raise AuditError("Unexpected repository response.")
        total=metadata.get("stargazers_count")
        if type(total) is not int or total<0: raise AuditError("Missing repository star count.")
        rows=[]; warnings=[]; malformed=0
        detail_available=bool(self.token) or total==0
        if not self.token and total:
            warnings.append("Public metadata only. Add an authorized GitHub token to access the dated stargazer list.")
        if total and self.token:
            for page in range(1,limit//100+1):
                try:
                    batch=self.get(f"{base}/stargazers?per_page=100&page={page}",star=True)
                    if not isinstance(batch,list): raise AuditError("Unexpected stargazer response.")
                except AccessDenied:
                    detail_available=bool(rows)
                    warnings.append("GitHub restricted access to the stargazer list. Use a token authorized for this repository. No access restriction was bypassed.")
                    break
                except AuditError as exc:
                    if not rows: raise
                    warnings.append("Star sampling stopped: "+str(exc))
                    break
                for item in batch:
                    u=item.get("user") if isinstance(item,dict) else None
                    uid=u.get("id") if isinstance(u,dict) else None
                    if type(uid) is not int or uid<=0:
                        malformed+=1
                        continue
                    rows.append(dict(id=uid,starred_at=item.get("starred_at"),login=u.get("login")))
                if len(batch)<100 or len(rows)>=total: break
        if malformed:
            warnings.append(f"Malformed stargazer records ignored: {malformed}.")
        # Spread profile requests over the returned sample; no per-account results leave the engine.
        if rows and profiles:
            k=min(profiles,len(rows))
            for idx in [i*len(rows)//k for i in range(k)]:
                row=rows[idx]; login=row.get("login")
                if not isinstance(login,str) or not re.fullmatch(r"[A-Za-z0-9-]{1,100}",login): continue
                try:
                    p=self.get("/users/"+quote(login,safe=""))
                    if not isinstance(p,dict): raise AuditError("Unexpected profile response.")
                    row.update(created_at=p.get("created_at"),public_repos=p.get("public_repos"))
                except AuditError as exc:
                    warnings.append("Profile enrichment stopped: "+str(exc)); break
        warnings.append("Live results reflect the returned API pages, not a random sample. Profile metrics use only the enriched subset.")
        result=analyze(repo,rows,total,"GitHub REST API - authorized read-only access" if self.token and detail_available else "GitHub REST API - repository metadata only",warnings)
        result["detail_available"]=detail_available
        if not detail_available:
            result.update(observed=None,enriched=None,coverage=None,peak_count=None,peak_share=None,active_median=None,calendar_median=None)
            for signal in result["signals"]: signal["description"]="Unavailable: no access to dated star details."
        return result
