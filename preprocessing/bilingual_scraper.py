import csv
import time
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException

def extract_metadata_and_menu(driver, url):
    print(f" - Load from: {url}")
    driver.get(url)
    wait = WebDriverWait(driver, 15)
    
    metadata = {}
    
    try:
        # Wait until the restaurant title appears
        wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, "h1[data-testid='restaurant-title']")))
        
        # Logo
        try:
            logo_img = driver.find_element(By.CSS_SELECTOR, "img[data-testid='restaurant-image']")
            metadata['Logo'] = logo_img.get_attribute('src')
        except NoSuchElementException:
            metadata['Logo'] = ''
            
        # Name and Location
        try:
            title_elem = driver.find_element(By.CSS_SELECTOR, "h1[data-testid='restaurant-title']")
            # The name is usually the first text node before the <br> and <small>
            # .text returns "Name\nLocation", let's safely split
            full_text = title_elem.text.split('\n')
            metadata['Name'] = full_text[0].strip() if len(full_text) > 0 else ''
            
            try:
                small_elem = title_elem.find_element(By.TAG_NAME, "small")
                metadata['Location'] = small_elem.text.strip()
            except NoSuchElementException:
                # If <small> is missing, maybe it's the second part of \n
                metadata['Location'] = full_text[1].strip() if len(full_text) > 1 else ''
                
        except NoSuchElementException:
            metadata['Name'] = ''
            metadata['Location'] = ''
            
        # Cuisine
        try:
            cuisine_elem = driver.find_element(By.CSS_SELECTOR, "p[data-testid='cuisines']")
            metadata['Cuisine'] = cuisine_elem.text.strip()
        except NoSuchElementException:
            metadata['Cuisine'] = ''
            
        # Rating
        try:
            rating_elem = driver.find_element(By.CSS_SELECTOR, "div[data-testid='restaurant-rating-comp']")
            # E.g. "جيد جداً" or "Very Good"
            metadata['Rating'] = rating_elem.text.replace('\n', ' ').strip()
        except NoSuchElementException:
            metadata['Rating'] = ''
            
    except TimeoutException:
        print("   -> Timeout extracting page.")
        return None, []
        
    # --- FIX: Ensure categories are fetched from the API before scrolling ---
    try:
        # Wait up to 10s for the first menu category to physically appear in the DOM
        WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, "div[data-testid='menu-category']"))
        )
        time.sleep(2)  # Give React extra time to inject promo categories like "Offers"
    except TimeoutException:
        pass
        
    # Scroll to load the full menu by checking if the number of categories stabilizes
    last_cat_count = len(driver.find_elements(By.CSS_SELECTOR, "div[data-testid='menu-category']"))
    steady_count = 0
    
    for _ in range(12):  # Increased scroll attempts for very long menus
        driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
        time.sleep(2)  # Wait for network requests to trigger and render
        
        new_cat_count = len(driver.find_elements(By.CSS_SELECTOR, "div[data-testid='menu-category']"))
        
        # If the number of categories didn't increase, count it as steady
        if new_cat_count == last_cat_count:
            steady_count += 1
            if steady_count >= 2:  # Must remain steady twice to confirm we hit the true bottom
                break
        else:
            steady_count = 0  # Reset if new categories successfully popped up
            
        last_cat_count = new_cat_count
        
    menu_categories = []
    
    # Get all menu category sections
    cat_elems = driver.find_elements(By.CSS_SELECTOR, "div[data-testid='menu-category']")
    for cat_elem in cat_elems:
        try:
            cat_name = cat_elem.find_element(By.TAG_NAME, "h4").get_attribute("textContent").strip()
        except NoSuchElementException:
            cat_name = "Unknown"
            
        items = []
        item_elems = cat_elem.find_elements(By.CSS_SELECTOR, ".item-name")
        for item in item_elems:
            try:
                parent_box = item.find_element(By.XPATH, "..")
                meal_name = item.find_element(By.XPATH, "./div[1]").get_attribute("textContent").strip()
                
                desc = ""
                try:
                    desc_elem = item.find_element(By.CSS_SELECTOR, ".description")
                    desc = desc_elem.get_attribute("textContent").strip()
                except NoSuchElementException:
                    pass
                    
                price = ""
                try:
                    price_rating_elem = parent_box.find_element(By.CSS_SELECTOR, ".price-rating")
                    currency_elems = price_rating_elem.find_elements(By.CSS_SELECTOR, ".currency")
                    if currency_elems:
                        price = currency_elems[-1].get_attribute("textContent").strip()
                except NoSuchElementException:
                    pass
                    
                image_url = ""
                try:
                    img_elem = parent_box.find_element(By.CSS_SELECTOR, "img")
                    image_url = img_elem.get_attribute("src")
                except NoSuchElementException:
                    pass
                    
                items.append({
                    "Meal_Name": meal_name,
                    "Description": desc,
                    "Price": price,
                    "Image_URL": image_url
                })
            except NoSuchElementException:
                continue
                
        menu_categories.append({
            "Category_Name": cat_name,
            "Items": items
        })
        
    return metadata, menu_categories

def load_input_urls(csv_path):
    urls = []
    try:
        with open(csv_path, mode='r', encoding='utf-8-sig') as f:
            reader = csv.DictReader(f)
            for row in reader:
                url = row.get("URL")
                if url:
                    urls.append(url)
    except Exception as e:
        print(f"Error loading {csv_path}: {e}")
    return urls

def main():
    input_csv = "restaurants.csv"
    rest_details_csv = "restaurant_details.csv"
    meal_details_csv = "meal_details.csv"
    
    # Use max_limit for testing (set to None for sweeping all)
    max_limit = None
    
    urls = load_input_urls(input_csv)
    print(f"Total links: {len(urls)}.")
    if max_limit:
        print(f"Running in test mode for first {max_limit} limits. Set max_limit = None in python file to process all.")
        urls = urls[:max_limit]
        
    options = webdriver.ChromeOptions()
    # options.add_argument('--headless=new')
    driver = webdriver.Chrome(options=options)
    
    # Create output files and headers
    rest_fields = ["Logo_URL", "Name_AR", "Name_EN", "Location_AR", "Location_EN", 
                   "Cuisine_AR", "Cuisine_EN", "Rating_AR", "Rating_EN", "URL_AR", "URL_EN"]
    with open(rest_details_csv, mode='w', newline='', encoding='utf-8-sig') as f:
        csv.DictWriter(f, fieldnames=rest_fields).writeheader()
        
    meal_fields = ["Restaurant_Name_AR", "Restaurant_Name_EN", "Category_AR", "Category_EN", 
                   "Meal_Name_AR", "Meal_Name_EN", "Description_AR", "Description_EN", "Price", "Image_URL"]
    with open(meal_details_csv, mode='w', newline='', encoding='utf-8-sig') as f:
        csv.DictWriter(f, fieldnames=meal_fields).writeheader()
        
    for index, ar_url in enumerate(urls, 1):
        print(f"\n[{index}/{len(urls)}] Processing...")
        en_url = ar_url.replace("/ar/", "/", 1)
        
        # 1. Scrape Arabic
        print(" => Scraping AR")
        ar_meta, ar_menu = extract_metadata_and_menu(driver, ar_url)
        
        if not ar_meta:
            print("Skipped restaurant.")
            continue
            
        # 2. Scrape English
        print(" => Scraping EN")
        en_meta, en_menu = extract_metadata_and_menu(driver, en_url)
        
        if not en_meta:
            en_meta = {}
            en_menu = []
            
        # 3. Save Restaurant Metadata
        rest_data = {
            "Logo_URL": ar_meta.get("Logo", ""),
            "Name_AR": ar_meta.get("Name", ""),
            "Name_EN": en_meta.get("Name", ""),
            "Location_AR": ar_meta.get("Location", ""),
            "Location_EN": en_meta.get("Location", ""),
            "Cuisine_AR": ar_meta.get("Cuisine", ""),
            "Cuisine_EN": en_meta.get("Cuisine", ""),
            "Rating_AR": ar_meta.get("Rating", ""),
            "Rating_EN": en_meta.get("Rating", ""),
            "URL_AR": ar_url,
            "URL_EN": en_url
        }
        
        with open(rest_details_csv, mode='a', newline='', encoding='utf-8-sig') as f:
            csv.DictWriter(f, fieldnames=rest_fields).writerow(rest_data)
            
        # 4. Save Meals
        meals_to_write = []
        max_cats = max(len(ar_menu), len(en_menu))
        
        for i in range(max_cats):
            ar_cat = ar_menu[i] if i < len(ar_menu) else {"Category_Name": "Unknown", "Items": []}
            en_cat = en_menu[i] if i < len(en_menu) else {"Category_Name": "Unknown", "Items": []}
            
            max_items = max(len(ar_cat["Items"]), len(en_cat["Items"]))
            for j in range(max_items):
                ar_item = ar_cat["Items"][j] if j < len(ar_cat["Items"]) else {"Meal_Name": "", "Description": "", "Price": "", "Image_URL": ""}
                en_item = en_cat["Items"][j] if j < len(en_cat["Items"]) else {"Meal_Name": "", "Description": "", "Price": "", "Image_URL": ""}
                
                # Use Arabic price if English price is missing (or vice versa)
                price = en_item.get("Price", "") or ar_item.get("Price", "")
                image_url = en_item.get("Image_URL", "") or ar_item.get("Image_URL", "")
                
                meals_to_write.append({
                    "Restaurant_Name_AR": ar_meta.get("Name", ""),
                    "Restaurant_Name_EN": en_meta.get("Name", ""),
                    "Category_AR": ar_cat["Category_Name"],
                    "Category_EN": en_cat["Category_Name"],
                    "Meal_Name_AR": ar_item["Meal_Name"],
                    "Meal_Name_EN": en_item["Meal_Name"],
                    "Description_AR": ar_item["Description"],
                    "Description_EN": en_item["Description"],
                    "Price": price,
                    "Image_URL": image_url
                })
                
        if meals_to_write:
            with open(meal_details_csv, mode='a', newline='', encoding='utf-8-sig') as f:
                writer = csv.DictWriter(f, fieldnames=meal_fields)
                writer.writerows(meals_to_write)
            print(f" => Saved {len(meals_to_write)} meals.")
            
    driver.quit()
    print("\nFinished!")

if __name__ == "__main__":
    main()
