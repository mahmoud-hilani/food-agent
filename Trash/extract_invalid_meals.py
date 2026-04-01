import csv

CSV_FILE_PATH = "meals.csv"
OUTPUT_INVALID_CSV = "invalid_meals.csv"

def extract_invalid_rows():
    invalid_rows = []
    
    print(f"جاري قراءة الملف {CSV_FILE_PATH} للبحث عن الأسطر التالفة...")
    
    try:
        with open(CSV_FILE_PATH, 'r', encoding='utf-8-sig') as f:
            reader = csv.DictReader(f)
            original_fieldnames = reader.fieldnames
            
            # Start from row 2 (header is row 1)
            for row_idx, row in enumerate(reader, start=2):
                restaurant = row.get("اسم المطعم", "").strip()
                meal_title = row.get("اسم الوجبة", "").strip()
                price_str = row.get("السعر", "0").strip()
                
                is_valid = True
                reasons = []
                
                # بنفس منطق التنظيف في process_meals_csv.py
                if not restaurant:
                    is_valid = False
                    reasons.append("اسم المطعم مفقود")
                    
                if not meal_title:
                    is_valid = False
                    reasons.append("اسم الوجبة مفقود")
                    
                try:
                    price = float(price_str) if price_str else 0.0
                    if price <= 0:
                        is_valid = False
                        if not price_str:
                            reasons.append("السعر مفقود")
                        else:
                            reasons.append("السعر قيمته صفر أو أقل")
                except ValueError:
                    is_valid = False
                    reasons.append("صيغة السعر غير صحيحة (نصوص بدلاً من أرقام)")
                    
                if not is_valid:
                    row_data = dict(row)
                    row_data['رقم_السطر'] = row_idx
                    row_data['السبب'] = " | ".join(reasons)
                    invalid_rows.append(row_data)
                    
    except FileNotFoundError:
        print(f"❌ الملف {CSV_FILE_PATH} غير موجود في المجلد.")
        return
    except Exception as e:
        print(f"❌ حدث خطأ غير متوقع أثناء القراءة: {e}")
        return
        
    if not invalid_rows:
        print("🎉 ممتاز! لا توجد أي أسطر تالفة أو محذوفة، جميع البيانات نظيفة ومكتملة.")
        return
        
    print(f"⚠️ لقد تم العثور على {len(invalid_rows)} سطر غير صالح للاستخدام.")
    print(f"💾 جاري حفظ هذه الأسطر في ملف '{OUTPUT_INVALID_CSV}' ليسهل عليك مراجعتها...")
    
    output_fields = ["رقم_السطر", "السبب"] + (original_fieldnames if original_fieldnames else [])
    
    try:
        with open(OUTPUT_INVALID_CSV, 'w', encoding='utf-8-sig', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=output_fields)
            writer.writeheader()
            for r in invalid_rows:
                writer.writerow(r)
        print("✅ تم الحفظ بنجاح!")
    except Exception as e:
        print(f"❌ خطأ أثناء حفظ الملف: {e}")

if __name__ == "__main__":
    extract_invalid_rows()
