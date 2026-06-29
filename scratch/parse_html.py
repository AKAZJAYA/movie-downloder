import asyncio
import aiohttp
from urllib.parse import urlparse

async def run():
    url = "https://bot3.sonic-cloud.online/server1/qmsyfzbjcavekxfuwqbi/TV%20Series/32.Prison.Break/CineSubz.com%20-%20Prison%20Break%20S01E01%20BluRay-720P?ext=mp4"
    headers = {
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Referer": "https://cinesubz.net/",
        "Accept": "*/*"
    }

    async with aiohttp.ClientSession() as session:
        await session.get(url, headers=headers)
        parsed = urlparse(url)
        api_url = f"{parsed.scheme}://{parsed.netloc}/api/download-data{parsed.path}"
        if parsed.query:
            api_url += f"?{parsed.query}"
        api_headers = headers.copy()
        api_headers["Referer"] = url
        api_headers["Accept"] = "application/json"
        await session.get(api_url, headers=api_headers)

        async with session.get(url, headers=headers) as response:
            html = await response.text()
            with open("/Users/akazjaya/.gemini/antigravity-ide/brain/4fc6b323-33f2-4c73-b83c-6394b832e29f/scratch/page3.html", "w", encoding="utf-8") as f:
                f.write(html)
            print("Successfully dumped page3.html!")

asyncio.run(run())
