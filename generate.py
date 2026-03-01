#!/usr/bin/env python3
# generate.py - Automatically fetch icons and screenshots for Pasar packages
import json
import os
import time
from urllib.request import urlopen, Request
from urllib.error import URLError

# API Endpoints
FORMULA_API = 'https://formulae.brew.sh/api/formula.json'
CASK_API = 'https://formulae.brew.sh/api/cask.json'
FLATHUB_SEARCH_API = 'https://flathub.org/api/v2/search/{}'
FLATHUB_APP_API = 'https://flathub.org/api/v1/apps/{}'

# Output Directories
ICONS_DIR = os.path.join(os.path.dirname(__file__), 'icons')
SCREENSHOTS_DIR = os.path.join(os.path.dirname(__file__), 'screenshots')
os.makedirs(ICONS_DIR, exist_ok=True)
os.makedirs(SCREENSHOTS_DIR, exist_ok=True)

HEADERS = {'User-Agent': 'Pasar-Metadata-Generator/1.0'}

def fetch_json(url):
    req = Request(url, headers=HEADERS)
    try:
        with urlopen(req, timeout=10) as resp:
            return json.loads(resp.read().decode('utf-8'))
    except Exception as e:
        print(f"Error fetching {url}: {e}")
        return None

def fetch_image(url, save_path):
    if os.path.exists(save_path):
        return True # Already exists

    req = Request(url, headers=HEADERS)
    try:
        with urlopen(req, timeout=10) as resp:
            data = resp.read()
            if len(data) < 200:
                print(f"WARN: Image too small ({len(data)}b), skipping {url}")
                return False

            with open(save_path, 'wb') as f:
                f.write(data)
            return True
    except Exception as e:
        print(f"Failed pulling {url}: {e}")
        return False

def check_flathub(package_name):
    """Search Flathub API and return app ID if found."""
    # Flathub search uses q parameter
    search_url = FLATHUB_SEARCH_API.format(package_name)
    data = fetch_json(search_url)
    
    if data and 'hits' in data and len(data['hits']) > 0:
        # Assuming the first hit is the correct one
        return data['hits'][0]['app_id']
    return None

def get_flathub_metadata(app_id):
    """Get metadata for a specific Flathub app ID."""
    url = FLATHUB_APP_API.format(app_id)
    return fetch_json(url)

def process_package(pkg_name, pkg_homepage, is_cask=False):
    icon_path_png = os.path.join(ICONS_DIR, f"{pkg_name}.png")
    icon_path_ico = os.path.join(ICONS_DIR, f"{pkg_name}.ico")
    icon_path_svg = os.path.join(ICONS_DIR, f"{pkg_name}.svg")
    screenshot_path = os.path.join(SCREENSHOTS_DIR, f"{pkg_name}.jpg")
    
    needs_icon = not (os.path.exists(icon_path_png) or os.path.exists(icon_path_ico) or os.path.exists(icon_path_svg))
    needs_screenshot = not os.path.exists(screenshot_path)
    
    if not needs_icon and not needs_screenshot:
        return # Skip if we already have both

    print(f"Processing: {pkg_name}...")
    
    # 1. Try Flathub first (best quality)
    flathub_id = check_flathub(pkg_name)
    if flathub_id:
        app_data = get_flathub_metadata(flathub_id)
        if app_data:
            print(f"  Flathub Match: {flathub_id}")
            # Flathub Icon
            if needs_icon and 'iconUrl' in app_data:
                url = app_data['iconUrl']
                # Try to save with the correct extension
                ext = '.svg' if url.endswith('.svg') else '.png' if url.endswith('.png') else '.png'
                real_icon_path = os.path.join(ICONS_DIR, f"{pkg_name}{ext}")
                fetch_image(url, real_icon_path)
                needs_icon = not os.path.exists(real_icon_path)

            # Flathub Screenshot
            if needs_screenshot and 'screenshots' in app_data and len(app_data['screenshots']) > 0:
                first_screenshot = app_data['screenshots'][0]
                if 'imgDesktopUrl' in first_screenshot:
                    fetch_image(first_screenshot['imgDesktopUrl'], screenshot_path)
                    needs_screenshot = not os.path.exists(screenshot_path)
                elif 'thumbUrl' in first_screenshot:
                    fetch_image(first_screenshot['thumbUrl'], screenshot_path)
                    needs_screenshot = not os.path.exists(screenshot_path)

    # 2. Icon Fallback (DuckDuckGo via Homepage)
    if needs_icon and pkg_homepage:
        try:
            domain = pkg_homepage.replace('https://', '').replace('http://', '').strip('/').split('/')[0]
            if len(domain) > 3:
                ddg_url = f"https://icons.duckduckgo.com/ip3/{domain}.ico"
                print(f"  Fallback DDG: {ddg_url}")
                fetch_image(ddg_url, icon_path_ico)
        except Exception:
            pass


def main():
    print("Fetching Homebrew Formulae...")
    formulae = fetch_json(FORMULA_API) or []
    
    print("Fetching Homebrew Casks...")
    casks = fetch_json(CASK_API) or []

    popular_formulae = [
        'git', 'wget', 'curl', 'node', 'ffmpeg', 'htop',
        'vim', 'neovim', 'tmux', 'ripgrep', 'fzf', 'jq', 'bat', 'eza',
        'imagemagick', 'yt-dlp', 'gh', 'go', 'rust', 'php',
    ]

    popular_casks = [
        'firefox', 'google-chrome', 'visual-studio-code', 'vlc', 'iterm2',
        'slack', 'zoom', 'spotify', 'discord', 'rectangle', 'obsidian',
        'warp', 'tableplus', 'postman', 'docker', 'alfred',
    ]
    
    target_f = [f for f in formulae if f['name'] in popular_formulae]
    target_c = [c for c in casks if c['token'] in popular_casks]

    print(f"Found {len(target_f)} formulae and {len(target_c)} casks to process.")

    for pkg in target_f:
        process_package(pkg['name'], pkg.get('homepage'), is_cask=False)
        time.sleep(0.5)

    for pkg in target_c:
        process_package(pkg['token'], pkg.get('homepage'), is_cask=True)
        time.sleep(0.5)

    print("Generation complete!")

if __name__ == "__main__":
    main()
