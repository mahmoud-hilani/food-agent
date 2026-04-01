import csv
import time
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException

def scrape_restaurant_menu(url, restaurant_name, output_csv):
    # Setup Chrome options
    options = webdriver.ChromeOptions()
    # options.add_argument('--headless=new') # Uncomment to run in the background
    
    # Initialize the WebDriver
    driver = webdriver.Chrome(options=options)
    
    try:
        print(f"Loading menu for {restaurant_name} from {url}...")
        driver.get(url)
        
        # Wait for the menu categories to load
        print("Waiting for menu categories to load...")
        wait = WebDriverWait(driver, 15)
        wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, "div[data-testid='menu-category']")))
        
        # Scroll down progressively to ensure lazy-loaded items and sections are completely fetched
        print("Scrolling down to load all items...")
        last_height = driver.execute_script("return document.body.scrollHeight")
        for _ in range(6):  # Scroll a few times to bottom
            driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
            time.sleep(2)
            new_height = driver.execute_script("return document.body.scrollHeight")
            if new_height == last_height:
                break
            last_height = new_height
            
        print("Extracting menu data...")
        # Get all category sections
        categories_elems = driver.find_elements(By.CSS_SELECTOR, "div[data-testid='menu-category']")
        
        menu_items = []
        for cat_elem in categories_elems:
            try:
                # Extract Category Name
                # Using get_attribute("textContent") to get text even if accordion is visually collapsed
                category_name = cat_elem.find_element(By.TAG_NAME, "h4").get_attribute("textContent").strip()
            except NoSuchElementException:
                category_name = "بدون صنف"
                
            # Look for all item-name containers within this category
            item_name_elems = cat_elem.find_elements(By.CSS_SELECTOR, ".item-name")
            
            for item in item_name_elems:
                try:
                    # The parent of item-name usually contains the price on the right side
                    parent_box = item.find_element(By.XPATH, "..")
                    
                    # Meal Name: The first div inside .item-name
                    meal_name = item.find_element(By.XPATH, "./div[1]").get_attribute("textContent").strip()
                    
                    # Description: Look for a div with class 'description'
                    description = ""
                    try:
                        desc_elem = item.find_element(By.CSS_SELECTOR, ".description")
                        description = desc_elem.get_attribute("textContent").strip()
                    except NoSuchElementException:
                        pass
                        
                    # Price: Look for .price-rating inside the parent element
                    price = ""
                    try:
                        price_rating_elem = parent_box.find_element(By.CSS_SELECTOR, ".price-rating")
                        # Some items have discounts (an old price), we collect all currency spans and pick the last one
                        currency_elems = price_rating_elem.find_elements(By.CSS_SELECTOR, ".currency")
                        if currency_elems:
                            price = currency_elems[-1].get_attribute("textContent").strip()
                    except NoSuchElementException:
                        pass
                        
                    if meal_name:
                        menu_items.append({
                            "اسم المطعم": restaurant_name,
                            "الصنف": category_name,
                            "اسم الوجبة": meal_name,
                            "الوصف": description,
                            "السعر": price
                        })
                except NoSuchElementException:
                    continue
                    
        # Save extracted menu to CSV
        print(f"Found {len(menu_items)} menu items. Saving to {output_csv}...")
        # Using utf-8-sig to ensure Arabic characters display perfectly in Microsoft Excel
        fieldnames = ["اسم المطعم", "الصنف", "اسم الوجبة", "الوصف", "السعر"]
        with open(output_csv, mode='w', newline='', encoding='utf-8-sig') as file:
            writer = csv.DictWriter(file, fieldnames=fieldnames)
            writer.writeheader()
            for r in menu_items:
                writer.writerow(r)
                
        print("Menu scraping completed successfully!")
                
    except TimeoutException:
        print("Timed out waiting for the page to load. The structure of the website might have changed or internet is slow.")
    finally:
        # Give a small pause before closing the browser
        time.sleep(1)
        driver.quit()

if __name__ == "__main__":
    # Example URL for a restaurant (replace with an actual URL when running)
    target_url = "https://www.talabat.com/ar/uae/restaurant/776688/burgerz-jumeirah-3?aid=1252"
    
    # You can change this restaurant name dynamically if you wrap everything in a master script later
    target_restaurant_name = "برجرز" 
    output_filename = "menu_items.csv"
    
    scrape_restaurant_menu(target_url, target_restaurant_name, output_filename)
