"""Match a job to a target role and give it a 0-100 score with reasons."""
from __future__ import annotations

import datetime as dt
import re

from . import language
from .models import Job
from .text import first_keyword, has_keyword

ELIGIBILITY_POINTS = {"europe": 15, "finland": 12, "worldwide": 12, "unclear": 5, "eu_country": 2}
YEARS = re.compile(r"(\d{1,2})\s*\+?\s*(?:-\s*\d{1,2}\s*)?(?:years?|yrs?)", re.I)
CONTRACT = re.compile(r"\b(contract(or)?|freelance|part[- ]time|hourly|1099|b2b)\b", re.I)


def match_role(job: Job, cfg: dict) -> str | None:
    title = (job.title or "").lower()
    haystack = title
    if job.match_full_text:
        # Free-text posts (Hacker News) often list several roles, so read the whole post
        # and do not let one excluded word in the header drop it.
        haystack = f"{title} {(job.description or '').lower()}"
    elif first_keyword(title, cfg.get("exclude_title", [])):
        return None
    for role in cfg["roles"]:
        if first_keyword(haystack, role["title_any"]):
            return role["name"]
    return None


def level_of(title: str, cfg: dict) -> str:
    t = (title or "").lower()
    levels = cfg.get("levels", {})
    for name in ("staff", "junior", "senior"):
        if first_keyword(t, levels.get(name, [])):
            return name
    return "mid"


_SAL_NUM = re.compile(r"(\d{1,3}(?:[.,]\d{3})+|\d+(?:[.,]\d+)?)\s*(k|K)?")
_FX = {"chf": 1.05, "£": 1.15, "gbp": 1.15, "$": 0.9, "usd": 0.9, "€": 1.0, "eur": 1.0}


def salary_eur(text: str) -> tuple[float, float] | None:
    """Rough yearly (min, max) in EUR from a salary string such as "€45K – €55K" or "$3.5k–$5k/month"."""
    if not text:
        return None
    t = text.lower()
    if re.search(r"\b(ca|au|nz)\$|cad|aud|inr|₹|pln|zł|sek|nok|dkk", t):
        return None                                   # other currencies: too unsure to judge
    rate = next((v for k, v in _FX.items() if k in t), 1.0)
    vals = []
    for num, k in _SAL_NUM.findall(text):
        n = num.replace(",", "").replace(".", "") if re.fullmatch(r"\d{1,3}(?:[.,]\d{3})+", num) else num.replace(",", ".")
        try:
            v = float(n)
        except ValueError:
            continue
        if k:
            v *= 1000
        vals.append(v)
    if not vals:
        return None
    if re.search(r"month|mes|/mo\b|monthly", t):
        vals = [v * 12 for v in vals]
    elif re.search(r"hour|hora|/h\b", t):
        vals = [v * 1700 for v in vals]
    vals = [v for v in vals if v >= 5000]               # drop stray small numbers
    if not vals:
        return None
    return min(vals) * rate, max(vals) * rate


def years_required(desc: str) -> int | None:
    vals = [int(m.group(1)) for m in YEARS.finditer(desc or "") if 0 < int(m.group(1)) <= 15]
    return max(vals) if vals else None


def score(job: Job, cfg: dict, today: dt.date | None = None) -> None:
    """Fill job.level, job.score and job.reasons. job.role and job.eligibility must be set."""
    today = today or dt.date.today()
    weights = {r["name"]: float(r.get("weight", 1)) for r in cfg["roles"]}
    reasons: list[str] = []
    total = 40 * weights.get(job.role, 0.5)

    text = f"{job.title} {job.description}".lower()
    skills = [s for s in cfg.get("profile", {}).get("skills", []) if has_keyword(text, s)]
    total += min(len(skills), 8) / 8 * 25
    if skills:
        reasons.append("skills: " + ", ".join(skills[:6]))

    job.level = level_of(job.title, cfg)
    total += {"junior": 15, "mid": 8, "senior": 0, "staff": -10}[job.level]
    if job.level == "junior":
        reasons.append("junior-friendly title")
    elif job.level in ("senior", "staff"):
        reasons.append(f"{job.level}-level title")

    yrs = job.llm_min_years if job.llm_min_years >= 0 else years_required(job.description)
    if yrs and yrs >= 5:
        total -= 8
        reasons.append(f"asks for {yrs}+ years")
    elif yrs:
        reasons.append(f"asks for {yrs}+ years")

    total += ELIGIBILITY_POINTS.get(job.eligibility, 0)

    if job.llm_employment in ("contractor", "either") or (
            job.llm_employment in ("", "unknown") and CONTRACT.search(f"{job.employment_type} {job.title} {job.description[:1500]}")):
        total += 5
        reasons.append("contract or part-time possible")

    if job.posted:
        try:
            age = (today - dt.date.fromisoformat(job.posted[:10])).days
            if age <= 7:
                total += 5
                reasons.append("posted this week")
            elif age <= 30:
                total += 2
        except ValueError:
            pass

    floor = cfg.get("min_salary_eur")
    sal = salary_eur(job.salary) if floor else None
    if sal:
        lo, hi = sal
        if hi < floor:
            total -= 40                                 # pays below your floor: sinks below min_score
            reasons.append(f"pays below {floor // 1000}k ({job.salary})")
        elif lo >= floor * 1.25:
            total += 10
            reasons.append(f"pays well ({job.salary})")
        else:
            total += 5
            reasons.append(f"salary published ({job.salary})")

    if not job.language:
        job.language = language.detect(job.title, job.description)
    if job.language != "en":
        total -= cfg.get("language_penalty", 15)
        reasons.append({"fi": "posting is in Finnish", "de": "posting is in German"}.get(job.language, "posting is not in English"))
    elif job.llm_languages:
        total -= cfg.get("language_penalty", 15)
        reasons.append("requires " + " and ".join(job.llm_languages[:2]))

    job.score = max(0, min(100, round(total)))
    job.reasons = reasons
