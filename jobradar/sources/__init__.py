from .base import Source
from .linkedin import LinkedInSource
from .bayt import BaytSource
from .naukri import NaukriGulfSource
from .ats import ATSBoardsSource
from .remoteapi import RemoteJobsAPI

# Bayt/Naukri/GulfTalent are behind Cloudflare/login walls — disabled until
# we add a Playwright-based connector. Re-enable by flipping `enabled`.
ALL_SOURCES = [LinkedInSource, RemoteJobsAPI, ATSBoardsSource, BaytSource, NaukriGulfSource]
ACTIVE_SOURCES = [s for s in ALL_SOURCES if s.enabled]
