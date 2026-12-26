"""Example: post text + media. Set env vars first (see docs/SETUP.md)."""
from curiouser_x import XClient

if __name__ == "__main__":
    client = XClient()
    print(client.me())
    print(client.post_text("Curiouser and curiouser. — Alice, building in public"))
    # print(client.post_with_media("From the archive, Ch.1.", ["selfie.jpg"]))
