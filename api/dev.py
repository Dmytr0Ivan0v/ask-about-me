"""dev: the API with the admin open, for make api; not in the image."""

from ask_api import admin
from ask_api.app import app

# no Cloudflare Access in front of a laptop
app.dependency_overrides[admin.signed_in] = lambda: None
