import logging
import urllib.parse
import requests
from playwright.sync_api import sync_playwright
from app.core.config import settings

logger = logging.getLogger(__name__)

def scrape_with_serpapi(query: str) -> list[dict]:
    """
    Search Google Maps using SerpApi.
    """
    if not settings.SERPAPI_API_KEY:
        logger.info("SerpApi API key not configured. Skipping SerpApi.")
        return []

    url = "https://serpapi.com/search.json"
    params = {
        "engine": "google_maps",
        "q": query,
        "api_key": settings.SERPAPI_API_KEY
    }

    try:
        logger.info(f"Attempting SerpApi search for query: {query}")
        response = requests.get(url, params=params, timeout=15)
        response.raise_for_status()
        data = response.json()

        # SerpApi returns either place_results (single match) or local_results (multiple matches)
        results = []
        if "place_results" in data:
            place = data["place_results"]
            results.append({
                "name": place.get("title", ""),
                "address": place.get("address", ""),
                "phone": place.get("phone", ""),
                "website": place.get("website", ""),
                "rating": place.get("rating", "N/A"),
                "reviews_count": place.get("reviews", "N/A"),
                "maps_url": place.get("gps_coordinates", {}).get("link", ""),
                "source": "SerpApi"
            })
        elif "local_results" in data:
            for place in data["local_results"]:
                results.append({
                    "name": place.get("title", ""),
                    "address": place.get("address", ""),
                    "phone": place.get("phone", ""),
                    "website": place.get("website", ""),
                    "rating": place.get("rating", "N/A"),
                    "reviews_count": place.get("reviews", "N/A"),
                    "maps_url": place.get("gps_coordinates", {}).get("link", "") or place.get("link", ""),
                    "source": "SerpApi"
                })
        
        logger.info(f"SerpApi found {len(results)} results.")
        return results

    except Exception as e:
        logger.error(f"SerpApi request failed: {str(e)}")
        return []


def scrape_with_playwright(query: str) -> list[dict]:
    """
    Fallback scraper using Playwright to search Google Maps and extract company details.
    Supports scrolling the list view and extracting multiple result listings.
    """
    logger.info(f"Starting Playwright fallback scraping for query: {query}")
    results = []

    with sync_playwright() as p:
        browser_args = []
        # Configure proxy if available
        browser_kwargs = {
            "headless": settings.PLAYWRIGHT_HEADLESS,
        }
        if settings.PROXY_SERVER:
            # Parse proxy URL
            parsed_proxy = urllib.parse.urlparse(settings.PROXY_SERVER)
            proxy_config = {"server": f"{parsed_proxy.scheme}://{parsed_proxy.hostname}:{parsed_proxy.port}"}
            if parsed_proxy.username and parsed_proxy.password:
                proxy_config["username"] = parsed_proxy.username
                proxy_config["password"] = parsed_proxy.password
            browser_kwargs["proxy"] = proxy_config
            logger.info("Using proxy settings for Playwright.")

        browser = p.chromium.launch(**browser_kwargs)
        # Set viewport size and user agent to look like a standard desktop browser
        context = browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            viewport={"width": 1280, "height": 800}
        )
        page = context.new_page()

        try:
            # Format the Google Maps search URL directly
            search_url = f"https://www.google.com/maps/search/{urllib.parse.quote_plus(query)}"
            logger.info(f"Navigating to {search_url}")
            page.goto(search_url, wait_until="domcontentloaded")

            # Handle Cookie Consent Banner if present
            try:
                consent_selector = 'button:has-text("Accept all"), button:has-text("Agree"), button:has-text("Accept"), button:has-text("Admitir todo"), button:has-text("Acepto")'
                consent_btn = page.locator(consent_selector)
                if consent_btn.is_visible(timeout=3000):
                    logger.info("Cookie consent dialog detected, clicking Accept.")
                    consent_btn.click()
                    page.wait_for_timeout(1000)
            except Exception:
                pass

            # Wait for either multiple-results list to load or a single direct-match detail card to render.
            try:
                page.wait_for_selector('a.hfpxzc, h1.DUwDvf', timeout=10000)
            except Exception as wait_err:
                logger.warning(f"Timeout waiting for Maps content to load: {str(wait_err)}")

            list_selector = "a.hfpxzc"
            list_elements = page.locator(list_selector)
            
            place_urls = []
            
            if list_elements.count() > 0:
                logger.info("Multiple results found in list view. Scrolling to load more listings.")
                
                # Scroll the list panel multiple times to load more items
                prev_count = 0
                for scroll_step in range(5):
                    current_count = list_elements.count()
                    if current_count == prev_count:
                        break
                    prev_count = current_count
                    
                    page.evaluate("""
                        const feed = document.querySelector('div[role="feed"]');
                        if (feed) {
                            feed.scrollTop = feed.scrollHeight;
                        }
                    """)
                    page.wait_for_timeout(1500)
                
                # Retrieve the URLs for all places loaded
                count = list_elements.count()
                logger.info(f"Total list items found after scrolling: {count}")
                limit = min(count, 20) # Limit to top 20 matches to balance depth vs time
                for i in range(limit):
                    el = list_elements.nth(i)
                    href = el.get_attribute("href")
                    if href:
                        if not href.startswith("http"):
                            href = f"https://www.google.com{href}"
                        if href not in place_urls:
                            place_urls.append(href)
            else:
                # Direct match redirection or single place display
                h1_selector = "h1.DUwDvf"
                if page.locator(h1_selector).is_visible():
                    logger.info("Direct match single place detail view detected.")
                    place_urls.append(page.url)

            # Scrape each URL
            for idx, url in enumerate(place_urls, 1):
                try:
                    logger.info(f"[{idx}/{len(place_urls)}] Navigating directly to detail page: {url}")
                    page.goto(url, wait_until="domcontentloaded")
                    page.wait_for_timeout(1500) # Wait for details card to render

                    name = "N/A"
                    rating = "N/A"
                    reviews_count = "N/A"
                    address = "N/A"
                    phone = "N/A"
                    website = "N/A"

                    # 1. Extract Name
                    h1_element = page.locator("h1.DUwDvf")
                    if h1_element.is_visible():
                        name = h1_element.text_content().strip()
                    else:
                        title = page.title()
                        if "Google Maps" in title:
                            name = title.replace(" - Google Maps", "").strip()

                    # 2. Extract Rating & Reviews
                    rating_selector = ".F7nice span"
                    rating_elements = page.locator(rating_selector)
                    if rating_elements.count() > 0:
                        rating = rating_elements.first.text_content().strip()
                        if rating_elements.count() > 1:
                            reviews_count = rating_elements.nth(1).text_content().strip().strip("()")

                    # 3. Extract Address
                    address_selector = 'button[data-item-id="address"]'
                    address_btn = page.locator(address_selector)
                    if address_btn.is_visible():
                        aria_label = address_btn.get_attribute("aria-label")
                        if aria_label:
                            address = aria_label.replace("Address:", "").replace("Dirección:", "").strip()

                    # 4. Extract Phone
                    phone_selector = 'button[data-item-id^="phone:tel:"]'
                    phone_btn = page.locator(phone_selector)
                    if phone_btn.is_visible():
                        aria_label = phone_btn.get_attribute("aria-label")
                        if aria_label:
                            phone = aria_label.replace("Phone:", "").replace("Teléfono:", "").strip()

                    # 5. Extract Website
                    website_selector = 'a[data-item-id="authority"]'
                    website_link = page.locator(website_selector)
                    if website_link.is_visible():
                        href = website_link.get_attribute("href")
                        if href:
                            website = href
                    else:
                        website_btn_selector = 'button[data-item-id="authority"]'
                        website_btn = page.locator(website_btn_selector)
                        if website_btn.is_visible():
                            aria_label = website_btn.get_attribute("aria-label")
                            if aria_label:
                                website = aria_label.replace("Website:", "").replace("Sitio web:", "").strip()

                    if name and name != "N/A" and name != "Google Maps":
                        results.append({
                            "name": name,
                            "address": address,
                            "phone": phone,
                            "website": website,
                            "rating": rating,
                            "reviews_count": reviews_count,
                            "maps_url": url,
                            "source": "Playwright"
                        })
                        logger.info(f"Successfully scraped details using Playwright: {name}")

                except Exception as detail_err:
                    logger.error(f"Error scraping details for url {url}: {str(detail_err)}")

        except Exception as e:
            logger.error(f"Playwright scraping encountered an error: {str(e)}")
        finally:
            context.close()
            browser.close()

    return results


def scrape_google_maps(company: str) -> list[dict]:
    """
    Tries SerpApi first. If it fails or returns no results, falls back to Playwright.
    """
    # 1. Try SerpApi
    results = scrape_with_serpapi(company)
    if results:
        return results

    # 2. Fallback to Playwright
    logger.info("SerpApi produced no results or was skipped. Falling back to Playwright.")
    return scrape_with_playwright(company)
