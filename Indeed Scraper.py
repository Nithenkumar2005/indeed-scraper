import pandas as pd
import time
import random
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException
from bs4 import BeautifulSoup

def scrape_with_selenium_and_bs4(job_title, location, num_pages):
    """
    Scrapes job listings by controlling a browser with Selenium
    and parsing the HTML with BeautifulSoup.
    """
    
    # Initialize Chrome WebDriver
    options = webdriver.ChromeOptions()
    options.add_argument("--start-maximized")
    # options.add_argument("--headless") # Optional: run without opening a browser window
    options.add_argument("user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/92.0.4515.107 Safari/537.36")
    
    try:
        driver = webdriver.Chrome(options=options)
    except Exception as e:
        print("\n❌ Error initializing WebDriver. Make sure chromedriver is in your PATH or the same directory.")
        print(f"Error details: {e}")
        return pd.DataFrame()

    all_jobs_data = []
    
    print(f"\n🚀 Starting scrape for '{job_title}' in '{location}' for {num_pages} page(s)...")

    # Construct the initial URL
    search_url = f"https://in.indeed.com/jobs?q={job_title.replace(' ', '+')}&l={location.replace(' ', '+')}"
    driver.get(search_url)

    for page in range(num_pages):
        print(f"\n📄 Scraping page {page + 1}...")
        
        try:
            WebDriverWait(driver, 15).until(
                EC.presence_of_element_located((By.ID, "mosaic-provider-jobcards"))
            )
            job_cards = driver.find_elements(By.CLASS_NAME, "job_seen_beacon")
            
            if not job_cards:
                print("No job cards found on this page.")
                break

            for card in job_cards:
                try:
                    driver.execute_script("arguments[0].scrollIntoView(true);", card)
                    time.sleep(random.uniform(0.5, 1.5))
                    card.click()
                    WebDriverWait(driver, 10).until(
                        EC.presence_of_element_located((By.ID, "jobsearch-ViewjobPaneWrapper"))
                    )
                except Exception as e:
                    print(f"   - Warning: Could not click job card or pane did not load. Skipping. Details: {e}")
                    continue
                
                soup = BeautifulSoup(driver.page_source, 'html.parser')
                
                job_pane = soup.find('div', id='jobsearch-ViewjobPaneWrapper')
                if not job_pane:
                    print("   - Warning: Could not find job pane in parsed HTML. Skipping.")
                    continue

                job_data = {}
                
                title_tag = job_pane.find('h2', class_=lambda x: x and 'jobsearch-JobInfoHeader-title' in x)
                company_tag = job_pane.find('div', {'data-testid': 'inlineHeader-companyName'})
                location_tag = job_pane.find('div', {'data-testid': 'inlineHeader-companyLocation'})
                description_tag = job_pane.find('div', id='jobDescriptionText')
                salary_tag = job_pane.find('div', id='salaryInfoAndJobType')
                
                # --- ROBUST DATE FINDER (Corrected) ---
                date_posted_text = "N/A"
                # Method 1: Try the most stable attribute first.
                date_posted_tag = job_pane.find('span', {'data-testid': 'job-age'})
                if date_posted_tag:
                    date_posted_text = date_posted_tag.get_text(strip=True)
                else:
                    # Method 2: Find the footer and search for text with date-related keywords.
                    # This is more precise and avoids grabbing "Report job".
                    footer = soup.find('div', class_='jobsearch-JobMetadataFooter')
                    if footer:
                        date_div = footer.find('div', string=lambda text: text and any(keyword in text for keyword in ['ago', 'Posted', 'Just posted']))
                        if date_div:
                            date_posted_text = date_div.get_text(strip=True)

                job_data['title'] = title_tag.get_text(strip=True).replace('- job post', '') if title_tag else "N/A"
                job_data['company'] = company_tag.get_text(strip=True) if company_tag else "N/A"
                job_data['location'] = location_tag.get_text(strip=True) if location_tag else "N/A"
                job_data['date_posted'] = date_posted_text
                job_data['description'] = description_tag.get_text(separator='\n', strip=True) if description_tag else "N/A"
                job_data['salary'] = salary_tag.get_text(strip=True) if salary_tag else "Not specified"
                job_data['url'] = driver.current_url

                all_jobs_data.append(job_data)
                print(f"  ✅ Scraped: {job_data['title']} at {job_data['company']}")

            if page < num_pages - 1:
                try:
                    next_button = driver.find_element(By.CSS_SELECTOR, "[data-testid='pagination-page-next']")
                    next_button.click()
                except NoSuchElementException:
                    print("No 'Next' button found. Reached the last page.")
                    break

        except TimeoutException:
            print(f"Timed out waiting for job cards on page {page + 1}.")
            break
        except Exception as e:
            print(f"An unexpected error occurred on page {page + 1}: {e}")
            break

    driver.quit()
    print("\n🏁 Scraping finished.")
    
    if not all_jobs_data:
        print("No data was scraped.")
        return pd.DataFrame()
        
    return pd.DataFrame(all_jobs_data)

if __name__ == "__main__":
    print("--- Indeed Job Scraper ---")
    job_title_input = input("▶ Enter the job title to search for (e.g., Data Analyst): ")
    location_input = input("▶ Enter the location (e.g., Bengaluru, Remote): ")
    
    while True:
        try:
            pages_input = int(input("▶ Enter the number of pages to scrape: "))
            if pages_input > 0:
                break
            else:
                print("Please enter a number greater than 0.")
        except ValueError:
            print("Invalid input. Please enter a whole number.")

    job_df = scrape_with_selenium_and_bs4(job_title_input, location_input, pages_input)

    if not job_df.empty:
        filename_base = f"{job_title_input.replace(' ', '_')}_{location_input.replace(' ', '_')}"
        
        print("\n💾 Saving data to files...")
        
        csv_file = f"{filename_base}.csv"
        job_df.to_csv(csv_file, index=False, encoding='utf-8')
        print(f"   -> Data successfully saved to {csv_file}")
        
        json_file = f"{filename_base}.json"
        job_df.to_json(json_file, orient='records', indent=4, force_ascii=False)
        print(f"   -> Data successfully saved to {json_file}")
        
        excel_file = f"{filename_base}.xlsx"
        job_df.to_excel(excel_file, index=False)
        print(f"   -> Data successfully saved to {excel_file}")