import json
import csv

def merge_cuisines_into_meals(restaurants_csv, meals_json, output_json):
    # 1. إنشاء قاموس فارغ لحفظ المطاعم وتصنيفاتها
    restaurant_dict = {}

    # 2. قراءة ملف المطاعم (CSV)
    try:
        with open(restaurants_csv, mode='r', encoding='utf-8-sig') as csv_file:
            # استخدام DictReader لقراءة الأعمدة بناءً على أسمائها
            csv_reader = csv.DictReader(csv_file)
            for row in csv_reader:
                # تنظيف اسم المطعم من أي مسافات زائدة لتجنب أخطاء المطابقة
                rest_name = row['Name'].strip()
                
                # تحويل النص (نباتي، برجر،...) إلى مصفوفة (List) وتنظيفها
                cuisines_string = row['Cuisine']
                cuisines_list = [c.strip() for c in cuisines_string.split(',')]
                
                # حفظها في القاموس
                restaurant_dict[rest_name] = cuisines_list
                
    except FileNotFoundError:
        print(f"❌ لم يتم العثور على ملف المطاعم: {restaurants_csv}")
        return

    # 3. قراءة ملف الوجبات (JSON)
    try:
        with open(meals_json, mode='r', encoding='utf-8') as json_file:
            meals = json.load(json_file)
    except FileNotFoundError:
        print(f"❌ لم يتم العثور على ملف الوجبات: {meals_json}")
        return

    # 4. عملية الدمج (The Magic)
    matched_count = 0
    missed_count = 0

    for meal in meals:
        # أخذ اسم المطعم من الوجبة
        meal_rest_name = meal.get('restaurant_name', '').strip()
        
        # البحث عن اسم المطعم في القاموس
        if meal_rest_name in restaurant_dict:
            # إذا وجدناه، نضيف حقل جديد للوجبة اسمه 'cuisines'
            meal['cuisines'] = restaurant_dict[meal_rest_name]
            matched_count += 1
        else:
            # إذا لم نجده، نضع مصفوفة فارغة ونطبع تنبيهاً
            meal['cuisines'] = []
            missed_count += 1
            # يمكنك إزالة علامة الـ # من السطر القادم لمعرفة أسماء المطاعم التي لم تتطابق
            # print(f"⚠️ تحذير: لم يتم العثور على تصنيفات لمطعم '{meal_rest_name}'")

    # 5. حفظ الوجبات بعد التحديث في ملف JSON جديد
    with open(output_json, mode='w', encoding='utf-8') as out_file:
        json.dump(meals, out_file, ensure_ascii=False, indent=4)

    print("-" * 30)
    print(f"✅ تمت العملية بنجاح!")
    print(f"🍔 وجبات تم ربطها بنجاح: {matched_count}")
    print(f"❓ وجبات لم نجد مطعمها: {missed_count}")
    print(f"📁 تم حفظ الملف الجديد باسم: {output_json}")

# ==========================================
# تشغيل الكود
# ==========================================
if __name__ == "__main__":
    RESTAURANTS_FILE = 'restaurants.csv' # ضع مسار ملف المطاعم هنا
    MEALS_FILE = 'meals_processed.json'            # ضع مسار ملف الوجبات هنا
    OUTPUT_FILE = 'meals_with_cuisines.json' # اسم الملف النهائي
    
    merge_cuisines_into_meals(RESTAURANTS_FILE, MEALS_FILE, OUTPUT_FILE)