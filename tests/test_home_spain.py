"""Alex's config.yaml: remote from Spain, Java/Spring + Angular, no senior titles."""
import datetime as dt
from pathlib import Path

import yaml

from radar import eligibility, pipeline
from radar.models import Job

CFG = yaml.safe_load((Path(__file__).parent.parent / "config.yaml").read_text(encoding="utf-8"))
DESC = "Java 21, Spring Boot, Angular and PostgreSQL on Azure. 3+ years of experience. English. REST APIs, Docker."


def _job(i, title, loc, remote=True, desc=DESC):
    return Job(source="ashby", source_id=str(i), company="TestCo", title=title, url=f"https://x/{i}",
               location=loc, remote=remote, description=desc, posted="2026-12-08")


def test_spain_config_keeps_remote_spain_and_europe_only():
    jobs = [
        _job(1, "Full Stack Engineer (Java/Angular)", "Remote - Spain"),
        _job(2, "Software Engineer", "Remote, Europe"),
        _job(3, "Backend Engineer - Java", "Madrid, Spain", remote=False),
        _job(4, "Senior Full Stack Engineer", "Remote - Spain"),
        _job(5, "Java Developer", "Remote - Germany"),
        _job(6, "Full Stack Engineer", "Remote - US only"),
    ]
    try:
        kept, _ = pipeline.process(jobs, CFG, dt.date(2026, 12, 10))
    finally:
        eligibility.configure({"country": "Finland", "remote_only": False,
                               "places": ["Finland", "Suomi", "Helsinki", "Espoo", "Vantaa", "Tampere", "Turku",
                                          "Oulu", "Nordics?", "Nordic countries"]})
    titles = {j.title for j in kept}
    assert titles == {"Full Stack Engineer (Java/Angular)", "Software Engineer"}


def test_salary_floor():
    from radar.scoring import salary_eur
    assert salary_eur("€45K – €55K") == (45000.0, 45000.0 + 10000.0)
    assert salary_eur("up to 29K €") == (29000.0, 29000.0)
    assert salary_eur("34.000 € - 38.000 €") == (34000.0, 38000.0)
    assert salary_eur("CA$200K – CA$300K") is None
