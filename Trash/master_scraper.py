import csv
import time
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException
        # the file used to generate resturant and meals 

def scrape_all_restaurants(driver, base_url, output_csv):
    print("======== المرحلة 1: جمع أسماء وروابط جميع المطاعم ========")
    all_restaurants = []
    seen_urls = set()
    
    wait = WebDriverWait(driver, 15)
    page_num = 1
    
    while True:
        # Construct URL with pagination
        page_url = f"{base_url}&page={page_num}" if "?" in base_url else f"{base_url}?page={page_num}"
        print(f"\nجاري فحص الصفحة {page_num}...")
        driver.get(page_url)
        
        try:
            # Wait for at least one vendor card
            wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, "div.vendor-card")))
        except TimeoutException:
            print("لم يتم العثور على مطاعم إضافية. تم الوصول للنهاية.")
            break
            
        # Scroll to ensure all lazy loaded cards are visible
        driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
        time.sleep(2)
        
        # In Talabat, the entire vendor card is usually wrapped in an <a> tag
        # We will find all <a> elements that contain a vendor-card
        a_tags = driver.find_elements(By.XPATH, "//a[.//div[contains(@class, 'vendor-card')]]")
        
        found_on_page = 0
        for a in a_tags:
            try:
                url = a.get_attribute("href")
                if not url or url in seen_urls:
                    continue
                    
                seen_urls.add(url)
                
                # The name is inside <h2>
                name_elem = a.find_element(By.TAG_NAME, "h2")
                name = name_elem.text.strip()
                
                # Cuisine is in the <div> right after <h2>
                cuisine_elem = a.find_element(By.XPATH, ".//h2/following-sibling::div[1]")
                cuisine = cuisine_elem.text.strip()
                
                all_restaurants.append({
                    "Name": name,
                    "Cuisine": cuisine,
                    "URL": url
                })
                found_on_page += 1
            except NoSuchElementException:
                continue
                
        print(f"تم العثور على {found_on_page} مطعم جديد. الإجمالي: {len(all_restaurants)}")
        
        # Check if "Next" button exists and is not disabled
        next_btns = driver.find_elements(By.CSS_SELECTOR, "a[rel='next']")
        if not next_btns:
            break
            
        next_btn = next_btns[0]
        parent_li = next_btn.find_element(By.XPATH, "..")
        if "-disabled" in parent_li.get_attribute("class"):
            break
            
        page_num += 1
        
    # Save to restaurants.csv
    print(f"\nجاري حفظ {len(all_restaurants)} مطعم في {output_csv}...")
    with open(output_csv, mode='w', newline='', encoding='utf-8-sig') as f:
        writer = csv.DictWriter(f, fieldnames=["Name", "Cuisine", "URL"])
        writer.writeheader()
        for r in all_restaurants:
            writer.writerow(r)
            
    print("تم إتمام المرحلة 1 بنجاح.")
    return all_restaurants


def scrape_all_menus(driver, restaurants_list, output_csv):
    print("\n======== المرحلة 2: استخراج المنيوهات لجميع المطاعم ========")
    
    # Write CSV Headers for meals.csv
    fieldnames = ["اسم المطعم", "الصنف", "اسم الوجبة", "الوصف", "السعر"]
    with open(output_csv, mode='w', newline='', encoding='utf-8-sig') as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        
    for i, rest in enumerate(restaurants_list, 1):
        name = rest['Name']
        url = rest['URL']
        print(f"\n[{i}/{len(restaurants_list)}] جاري استخراج منيو: {name}")
        
        driver.get(url)
        
        try:
            wait = WebDriverWait(driver, 15)
            # Wait for accordion/categories to load
            wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, "div[data-testid='menu-category']")))
            
            # Scroll down to load all items
            last_height = driver.execute_script("return document.body.scrollHeight")
            for _ in range(5):
                driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
                time.sleep(1.5)
                new_height = driver.execute_script("return document.body.scrollHeight")
                if new_height == last_height:
                    break
                last_height = new_height
                
            categories_elems = driver.find_elements(By.CSS_SELECTOR, "div[data-testid='menu-category']")
            menu_items = []
            
            for cat_elem in categories_elems:
                try:
                    category_name = cat_elem.find_element(By.TAG_NAME, "h4").get_attribute("textContent").strip()
                except NoSuchElementException:
                    category_name = "بدون صنف"
                    
                item_name_elems = cat_elem.find_elements(By.CSS_SELECTOR, ".item-name")
                
                for item in item_name_elems:
                    try:
                        parent_box = item.find_element(By.XPATH, "..")
                        meal_name = item.find_element(By.XPATH, "./div[1]").get_attribute("textContent").strip()
                        
                        description = ""
                        try:
                            desc_elem = item.find_element(By.CSS_SELECTOR, ".description")
                            description = desc_elem.get_attribute("textContent").strip()
                        except:
                            pass
                            
                        price = ""
                        try:
                            price_rating_elem = parent_box.find_element(By.CSS_SELECTOR, ".price-rating")
                            currency_elems = price_rating_elem.find_elements(By.CSS_SELECTOR, ".currency")
                            if currency_elems:
                                price = currency_elems[-1].get_attribute("textContent").strip()
                        except:
                            pass
                            
                        if meal_name:
                            menu_items.append({
                                "اسم المطعم": name, # استخدام الاسم والنظيف المستخرج من قائمة المطاعم السابقة
                                "الصنف": category_name,
                                "اسم الوجبة": meal_name,
                                "الوصف": description,
                                "السعر": price
                            })
                    except NoSuchElementException:
                        continue
                        
            # Save progressively
            if menu_items:
                with open(output_csv, mode='a', newline='', encoding='utf-8-sig') as file:
                    writer = csv.DictWriter(file, fieldnames=fieldnames)
                    for r in menu_items:
                        writer.writerow(r)
                print(f" -> تم الحفظ: {len(menu_items)} وجبة لتطبيق إكسل.")
            else:
                print(" -> لم يتم العثور على وجبات.")
                
        except TimeoutException:
            print(f" -> تخطي. انتهت المهلة أو لم يظهر المنيو للمطعم: {name}")
            
    print("\nتم إتمام جميع المهام! البيانات جاهزة في restaurants.csv و meals.csv")

def main():
    start_url = "https://www.talabat.com/uae/restaurants/1252/business-bay?cuisine=%D8%A8%D8%B1%D8%AC%D8%B1"
    
    options = webdriver.ChromeOptions()
    # options.add_argument('--headless=new')
    driver = webdriver.Chrome(options=options)
    
    try:
        # 1. جمع قائمة المطاعم وحفظها في restaurants.csv
        restaurants_list = scrape_all_restaurants(driver, start_url, "enrestaurants.csv")
        
        # 2. المرور على جميع الراوبط واستخراج المنيوهات في meals.csv
        if restaurants_list:
            scrape_all_menus(driver, restaurants_list, "enmeals.csv")
        else:
            print("لم يتم استخراج أي مطاعم في المرحلة الأولى.")
            
    finally:
        driver.quit()

if __name__ == "__main__":
    main()
