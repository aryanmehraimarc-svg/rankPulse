import os
import sys
import time
import random
import re
import json
import logging
import pandas as pd
import undetected_chromedriver as uc
uc.Chrome.__del__ = lambda self: None
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options
from bs4 import BeautifulSoup
import psutil

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('general.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.6045.105 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/118.0.5993.90 Safari/537.36",
    "Mozilla/5.0 (Windows NT 11.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/118.0.5993.70 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/117.0.5938.92 Safari/537.36",
    "Mozilla/5.0 (Windows NT 11.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/117.0.5938.60 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/116.0.5845.188 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/116.0.5845.140 Safari/537.36",
    "Mozilla/5.0 (Windows NT 11.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/115.0.5790.170 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/115.0.5790.110 Safari/537.36",
    "Mozilla/5.0 (Windows NT 11.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/114.0.5735.198 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/114.0.5735.130 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/113.0.5672.127 Safari/537.36",
    "Mozilla/5.0 (Windows NT 11.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/113.0.5672.93 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/112.0.5615.165 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/112.0.5615.137 Safari/537.36",
]

with open("config.json", "r") as f:
    config = json.load(f)

def input_keyword():
    file = config['general_input_sheet'].strip()
    if not os.path.isfile(file):
        raise FileNotFoundError(f"File '{file}' not found.")
    return pd.read_excel(file, header=None, usecols=[0]).dropna()[0].astype(str).tolist()

def start_browser():
    options = Options()
    args = [
        "--disable-blink-features=AutomationControlled",
        f'--user-agent={random.choice(USER_AGENTS)}',
        "--window-size=1920,1080",
        "--no-sandbox",
        "--disable-dev-shm-usage",
        "--disable-infobars",
        "--disable-extensions",
        "--disable-popup-blocking",
        "--headless=new"
    ]
    for arg in args:
        options.add_argument(arg)

    driver = uc.Chrome(options=options)
    driver.execute_cdp_cmd(
        "Page.addScriptToEvaluateOnNewDocument",
        {"source": 'Object.defineProperty(navigator, "webdriver", {get: () => undefined})'}
    )

    for attempt in range(3):
        try:
            driver.get("https://www.google.com/?gl=us&hl=en&pws=0&gws_rd=cr")
            break
        except Exception as e:
            if "ERR_NAME_NOT_RESOLVED" in str(e):
                time.sleep(2)
                continue
            raise
    logger.info("Browser started successfully.")
    return driver

def kill_chrome_zombies():
    killed = 0
    for proc in psutil.process_iter(["pid", "name"]):
        try:
            pname = proc.info["name"].lower()
            if "chrome" in pname or "chromedriver" in pname:
                proc.kill()
                killed += 1
        except (psutil.NoSuchProcess, psutil.AccessDenied) as e:
            logger.debug(f"Could not kill process {proc.info.get('pid')}: {str(e)}")
            continue
    if killed > 0:
        logger.info(f"Killed {killed} Chrome/ChromeDriver processes")
        
def restart_browser(driver):
    try:
        if driver:
            driver.quit()
    except:
        pass
    kill_chrome_zombies()
    return start_browser()

def detect_captcha(driver):
    html = driver.page_source.lower()
    strong_signals = [
        "our systems have detected unusual traffic",
        "id=\"captcha-form\"",
        "recaptcha",
    ]
    captcha_detected = any(signal in html for signal in strong_signals)
    if captcha_detected:
        logger.warning("CAPTCHA detected on the page")
    return captcha_detected

def submit_query(driver, keyword):
    try:
        search_box = WebDriverWait(driver, 5).until(
            EC.presence_of_element_located((By.NAME, "q"))
        )
        search_box.click()
        search_box.send_keys(Keys.CONTROL, 'a')
        search_box.send_keys(Keys.BACK_SPACE)
        time.sleep(random.uniform(0.3, 0.6))
        search_box.send_keys(keyword)
        search_box.send_keys(Keys.RETURN)
        return True
    except Exception as e:
        logger.warning(f"Primary query submission failed: {str(e)}")
        try:
            driver.get("https://www.google.com/?gl=us&hl=en&pws=0&gws_rd=cr")
            time.sleep(random.uniform(1, 2))
            search_box = WebDriverWait(driver, 5).until(
                EC.presence_of_element_located((By.NAME, "q"))
            )
            search_box.clear()
            search_box.send_keys(keyword)
            search_box.send_keys(Keys.RETURN)
            return True
        except Exception as e2:
            logger.error(f"Failed to submit query: {str(e2)}")
            return False

def wait_for_results(driver):
    try:
        WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.ID, "search")))
        time.sleep(random.uniform(1, 2))
        if detect_captcha(driver):
            return False
        return True
    except Exception as e:
        logger.error(f"Error waiting for results: {str(e)}")
        return False

def extract_links(driver):
    try:
        html = driver.page_source
        soup = BeautifulSoup(html, "html.parser")
        results = soup.select(".tF2Cxc .yuRUbf a")
        links = [result.get("href") for result in results if result.get("href")]
        return links
    except Exception as e:
        logger.error(f"Error extracting links: {str(e)}")
        return []

def check_target_links(links, keyword, df, rank_counter):
    try:
        targets = config.get('general_target_website', [])
        if isinstance(targets, str):
            targets = [targets]

        for href in links:
            rank_counter += 1
            if not href:
                continue
            for pattern in targets:
                if re.search(pattern, href, re.IGNORECASE):
                    logger.info(f"Found matching target for '{keyword}' at position {rank_counter}: {href}")
                    df.loc[len(df)] = [keyword, rank_counter, href]
                    return True, rank_counter
        return False, rank_counter
    except Exception as e:
        logger.error(f"Error checking target links: {str(e)}")
        return False, rank_counter

def click_next_page(driver):
    try:
        try:
            next_button = driver.find_element(By.ID, "pnnext")
        except:
            next_button = driver.find_element(By.LINK_TEXT, "Next")
        next_button.click()
        time.sleep(random.uniform(1, 2))
        return True
    except Exception as e:
        logger.warning(f"Could not navigate to next page: {str(e)}")
        return False


def search_scrap(driver, keyword, df):
    try:
        logger.info(f"Starting search for: {keyword}")

        if not submit_query(driver, keyword):
            raise Exception("Query submission failed")

        if not wait_for_results(driver):
            raise Exception("Failed to get search results (CAPTCHA or load error)")

        found = False
        rank_counter = 0

        for page in range(1, config["general_pages"] + 1):
            links = extract_links(driver)
            if not links:
                logger.warning(f"No links found on page {page}")
                break

            found, rank_counter = check_target_links(links, keyword, df, rank_counter)
            if found:
                logger.info(f"Found target for '{keyword}' at position {rank_counter}")
                return True

            if page < config["general_pages"]:
                if not click_next_page(driver):
                    logger.info("No more pages available")
                    break

        if not found:
            logger.info(f"Target not found for: {keyword}")
            df.loc[len(df)] = [keyword, "NA", "NA"]
        return True
    except Exception as e:
        logger.error(f"Error processing '{keyword}': {str(e)}")
        raise

def vpn_toggle(action):
    try:
        if action == "on":
            logger.info("Connecting VPN...")
            os.system("warp-cli connect")
            logger.info("VPN connected")
        elif action == "off":
            logger.info("Disconnecting VPN...")
            os.system("warp-cli disconnect")
            logger.info("VPN disconnected")
        time.sleep(3)
    except Exception as e:
        logger.error(f"Error toggling VPN: {str(e)}")
        raise

if __name__ == "__main__":
    try:
        logger.info("=== Starting RankPulse General Positioning Script ===")
        start_time = time.time()

        vpn_toggle("on")

        logger.info("Loading keywords...")
        keywords = input_keyword()
        if not keywords:
            logger.error("No keywords found in input file. Exiting.")
            sys.exit(1)

        logger.info(f"Loaded {len(keywords)} keywords for processing")

        column_names = ['Keyword', 'Rank', 'URL']
        df = pd.DataFrame(columns=column_names)

        driver = None

        try:
            for keyword in keywords:
                attempt, max_attempts = 0, 3
                vpn_restarts, max_vpn_restarts = 0, 2

                logger.info(f"Processing keyword: {keyword}")

                while True:
                    try:
                        if driver is None:
                            driver = start_browser()

                        driver.delete_all_cookies()
                        driver.execute_cdp_cmd("Network.clearBrowserCache", {})

                        logger.info(f"Attempt {attempt + 1} of {max_attempts}")
                        search_scrap(driver, keyword, df)
                        logger.info(f"Successfully processed: {keyword}")
                        break

                    except Exception as e:
                        logger.error(f"Error during search: {str(e)}")
                        driver = restart_browser(driver)

                    attempt += 1
                    if attempt >= max_attempts:
                        if vpn_restarts < max_vpn_restarts:
                            logger.warning(f"Max attempts reached. Restarting VPN ({vpn_restarts + 1}/{max_vpn_restarts})...")
                            driver = restart_browser(driver)
                            vpn_toggle("off")
                            time.sleep(5)
                            vpn_toggle("on")
                            vpn_restarts += 1
                            max_attempts += 2
                            logger.info("VPN restarted. Resuming...")
                        else:
                            logger.error(f"Failed after {max_attempts} attempts and {max_vpn_restarts} VPN restarts. Moving to next keyword.")
                            df.loc[len(df)] = [keyword, "NA", "NA"]
                            break

                    if attempt < max_attempts:
                        wait_time = random.uniform(2, 5)
                        time.sleep(wait_time)

                wait_time = random.uniform(3, 7)
                time.sleep(wait_time)

        except KeyboardInterrupt:
            logger.warning("Script interrupted by user")
        except Exception as e:
            logger.critical(f"Critical error: {str(e)}", exc_info=True)
        finally:
            try:
                if 'driver' in locals() and driver:
                    driver.quit()
            except Exception as e:
                logger.error(f"Error during final cleanup: {str(e)}")

            kill_chrome_zombies()
            vpn_toggle("off")

        try:
            output_file = 'general_output.xlsx'
            df.to_excel(output_file, index=False)

            total_keywords = len(keywords)
            processed_keywords = len(df)
            found_keywords = len(df[df['Rank'] != 'NA'])
            success_rate = (found_keywords / processed_keywords * 100) if processed_keywords > 0 else 0

            logger.info("=" * 60)
            logger.info("SEARCH SUMMARY")
            logger.info("-" * 60)
            logger.info(f"Total keywords: {total_keywords}")
            logger.info(f"Processed keywords: {processed_keywords}")
            logger.info(f"Keywords with results found: {found_keywords}")
            logger.info(f"Success rate: {success_rate:.1f}%")
            logger.info(f"Results saved to: {os.path.abspath(output_file)}")
            logger.info(f"Total execution time: {(time.time() - start_time) / 60:.1f} minutes")
            logger.info("=" * 60)
        except Exception as e:
            logger.error(f"Error saving results: {str(e)}")
            raise

    except Exception as e:
        logger.critical(f"Fatal error in main execution: {str(e)}", exc_info=True)
        sys.exit(1)
    finally:
        logger.info("Script execution completed")