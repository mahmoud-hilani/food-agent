#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
معالج بيانات المطاعم والوجبات
يقوم بقراءة ملف CSV وإضافة البيانات إلى Meilisearch مع تحويل الأعمدة إلى الإنجليزية
وإضافة تقييمات عشوائية
"""

import csv
import json
import random
from typing import List, Dict
import requests
from datetime import datetime

# ==================== إعدادات Meilisearch ====================
MEILISEARCH_URL = "http://localhost:7700"  # غيّر هذا إذا كان لديك URL مختلف
MEILISEARCH_API_KEY = "your_api_key_here"  # ضع مفتاح API الخاص بك
INDEX_NAME = "meals"  # اسم الفهرس

# ==================== إعدادات البيانات ====================
CSV_FILE_PATH = "meals.csv"  # مسار ملف CSV الخاص بك
OUTPUT_JSON_FILE = "meals_processed.json"  # اسم ملف الإخراج
BATCH_SIZE = 1000  # حجم الدفعة الواحدة (عدد الوجبات في كل دفعة)

# ==================== إعدادات عدد التقييمات ====================
REVIEWS_COUNT_MIN = 50
REVIEWS_COUNT_MAX = 5000


class RatingDistributor:
    """فئة لإنشاء تقييمات بناءً على التوزيع الواقعي"""
    
    def __init__(self):
        """تهيئة موزع التقييمات"""
        # التوزيع الواقعي للتقييمات
        self.rating_distribution = {
            5.0: 0.30,  # 30% من المطاعم
            4.0: 0.50,  # 50% من المطاعم (الأغلبية)
            3.0: 0.15,  # 15% من المطاعم
            2.0: 0.04,  # 4% من المطاعم
            1.0: 0.01   # 1% من المطاعم
        }
        self.current_index = 0
        self.total_meals = 0
        self.distribution_counts = {}
        
    def set_total_meals(self, total: int):
        """
        تعيين إجمالي عدد الوجبات
        
        Args:
            total: العدد الكلي للوجبات
        """
        self.total_meals = total
        self.current_index = 0
        self.distribution_counts = {
            5.0: int(total * self.rating_distribution[5.0]),
            4.0: int(total * self.rating_distribution[4.0]),
            3.0: int(total * self.rating_distribution[3.0]),
            2.0: int(total * self.rating_distribution[2.0]),
            1.0: int(total * self.rating_distribution[1.0])
        }
        
        print("\n📊 توزيع التقييمات المتوقع:")
        for rating, percentage in self.rating_distribution.items():
            count = self.distribution_counts[rating]
            print(f"   {'⭐' * int(rating)} ({rating}): {percentage * 100:.0f}% ({count} وجبة)")
    
    def get_next_rating(self) -> float:
        """
        الحصول على التقييم التالي وفقاً للتوزيع
        
        Returns:
            التقييم التالي مع تباين صغير
        """
        # ترتيب التقييمات حسب النسب المئوية
        ratings_order = [5.0, 4.0, 3.0, 2.0, 1.0]
        
        for rating in ratings_order:
            if self.distribution_counts[rating] > 0:
                self.distribution_counts[rating] -= 1
                # إضافة تباين صغير عشوائي (±0.3)
                variation = random.uniform(-0.3, 0.3)
                final_rating = max(1.0, min(5.0, rating + variation))
                self.current_index += 1
                return round(final_rating, 2)
        
        # في حالة نفاد جميع التقييمات (لا يجب أن يحدث)
        return 4.0


class MealsProcessor:
    """فئة لمعالجة بيانات المطاعم والوجبات"""
    
    def __init__(self, csv_path: str):
        """
        تهيئة المعالج
        
        Args:
            csv_path: مسار ملف CSV
        """
        self.csv_path = csv_path
        self.processed_meals = []
        self.rating_distributor = RatingDistributor()
        self.headers_mapping = {
            "اسم المطعم": "restaurant_name",
            "الصنف": "category",
            "اسم الوجبة": "meal_title",
            "الوصف": "description",
            "السعر": "price"
        }
    
    def read_csv(self) -> List[Dict]:
        """
        قراءة ملف CSV
        
        Returns:
            قائمة بقواميس تحتوي على بيانات الوجبات
        """
        meals = []
        try:
            with open(self.csv_path, 'r', encoding='utf-8-sig') as file:
                reader = csv.DictReader(file)
                for row_idx, row in enumerate(reader):
                    meals.append(row)
                    if (row_idx + 1) % 5000 == 0:
                        print(f"✅ تم قراءة {row_idx + 1} سطر من CSV")
            
            print(f"\n📊 إجمالي الصفوف المقروءة: {len(meals)}")
            return meals
        except FileNotFoundError:
            print(f"❌ خطأ: لم يتم العثور على الملف {self.csv_path}")
            return []
        except Exception as e:
            print(f"❌ خطأ أثناء قراءة الملف: {e}")
            return []
    
    def process_meals(self, meals: List[Dict]) -> List[Dict]:
        """
        معالجة البيانات وإضافة الحقول الجديدة باستخدام التوزيع الواقعي
        
        Args:
            meals: قائمة بيانات الوجبات من CSV
            
        Returns:
            قائمة بالبيانات المعالجة
        """
        processed = []
        skipped = 0
        
        print("\n🔄 جاري معالجة البيانات...")
        
        # المرحلة الأولى: تحديد إجمالي الوجبات الصحيحة
        print("📍 المرحلة 1: حساب عدد الوجبات الصحيحة...")
        valid_count = 0
        for meal in meals:
            restaurant = meal.get("اسم المطعم", "").strip()
            meal_title = meal.get("اسم الوجبة", "").strip()
            price_str = meal.get("السعر", "0").strip()
            
            if not restaurant or not meal_title:
                continue
            
            try:
                price = float(price_str) if price_str else 0.0
                if price > 0:
                    valid_count += 1
            except ValueError:
                continue
        
        print(f"✅ وجدنا {valid_count} وجبة صحيحة")
        
        # تهيئة موزع التقييمات
        self.rating_distributor.set_total_meals(valid_count)
        
        # المرحلة الثانية: معالجة الوجبات
        print("\n📍 المرحلة 2: معالجة الوجبات...")
        
        for idx, meal in enumerate(meals):
            try:
                # التحقق من البيانات الأساسية
                restaurant = meal.get("اسم المطعم", "").strip()
                meal_title = meal.get("اسم الوجبة", "").strip()
                price_str = meal.get("السعر", "0").strip()
                
                # تخطي الصفوف الفارغة أو غير الصحيحة
                if not restaurant or not meal_title:
                    skipped += 1
                    continue
                
                # تحويل السعر إلى float
                try:
                    price = float(price_str) if price_str else 0.0
                except ValueError:
                    skipped += 1
                    continue
                
                # تخطي الصفوف بسعر صفر
                if price == 0:
                    skipped += 1
                    continue
                
                # إنشاء وجبة معالجة مع التقييم من الموزع
                processed_meal = {
                    "id": len(processed) + 1,
                    "restaurant_name": restaurant,
                    "category": meal.get("الصنف", "").strip(),
                    "meal_title": meal_title,
                    "description": meal.get("الوصف", "").strip(),
                    "price": price,
                    "rating": self.rating_distributor.get_next_rating(),
                    "reviews_count": random.randint(REVIEWS_COUNT_MIN, REVIEWS_COUNT_MAX)
                }
                
                processed.append(processed_meal)
                
                # طباعة التقدم كل 5000 وجبة
                if len(processed) % 5000 == 0:
                    print(f"✅ تمت معالجة {len(processed)} وجبة")
            
            except Exception as e:
                print(f"⚠️ خطأ في معالجة الصف {idx}: {e}")
                skipped += 1
                continue
        
        # عرض الإحصائيات
        print(f"\n📈 النتائج:")
        print(f"   ✅ تمت معالجة: {len(processed)} وجبة")
        print(f"   ⏭️  تم تخطيها: {skipped} صفوف")
        
        # عرض إحصائيات التقييمات الفعلية
        self._show_rating_statistics(processed)
        
        return processed
    
    def _show_rating_statistics(self, meals: List[Dict]):
        """
        عرض إحصائيات التقييمات الفعلية
        
        Args:
            meals: قائمة الوجبات المعالجة
        """
        if not meals:
            return
        
        print(f"\n⭐ إحصائيات التقييمات الفعلية:")
        
        # عد التقييمات
        rating_counts = {5.0: 0, 4.0: 0, 3.0: 0, 2.0: 0, 1.0: 0}
        
        for meal in meals:
            rating = meal['rating']
            # تصنيف التقييم إلى أقرب قيمة صحيحة
            if rating >= 4.5:
                rating_counts[5.0] += 1
            elif rating >= 3.5:
                rating_counts[4.0] += 1
            elif rating >= 2.5:
                rating_counts[3.0] += 1
            elif rating >= 1.5:
                rating_counts[2.0] += 1
            else:
                rating_counts[1.0] += 1
        
        total = len(meals)
        print(f"   {'⭐' * 5} (5.0): {rating_counts[5.0]:6d} ({rating_counts[5.0]/total*100:5.1f}%)")
        print(f"   {'⭐' * 4} (4.0): {rating_counts[4.0]:6d} ({rating_counts[4.0]/total*100:5.1f}%)")
        print(f"   {'⭐' * 3} (3.0): {rating_counts[3.0]:6d} ({rating_counts[3.0]/total*100:5.1f}%)")
        print(f"   {'⭐' * 2} (2.0): {rating_counts[2.0]:6d} ({rating_counts[2.0]/total*100:5.1f}%)")
        print(f"   {'⭐' * 1} (1.0): {rating_counts[1.0]:6d} ({rating_counts[1.0]/total*100:5.1f}%)")
    
    def save_to_json(self, meals: List[Dict], output_path: str) -> bool:
        """
        حفظ البيانات المعالجة في ملف JSON
        
        Args:
            meals: قائمة البيانات المعالجة
            output_path: مسار ملف الإخراج
            
        Returns:
            True إذا نجحت العملية
        """
        try:
            with open(output_path, 'w', encoding='utf-8') as f:
                json.dump(meals, f, ensure_ascii=False, indent=2)
            print(f"\n💾 تم حفظ البيانات في: {output_path}")
            return True
        except Exception as e:
            print(f"❌ خطأ أثناء حفظ الملف: {e}")
            return False
    
    def display_sample(self, meals: List[Dict], sample_size: int = 3):
        """
        عرض عينة من البيانات المعالجة
        
        Args:
            meals: قائمة البيانات
            sample_size: عدد العينات المراد عرضها
        """
        if not meals:
            print("❌ لا توجد بيانات لعرضها")
            return
        
        print("\n📋 عينة من البيانات المعالجة:")
        print("=" * 80)
        
        for i, meal in enumerate(meals[:sample_size]):
            print(f"\n📍 الوجبة {i+1}:")
            print(f"   ID: {meal['id']}")
            print(f"   المطعم: {meal['restaurant_name']}")
            print(f"   القسم: {meal['category']}")
            print(f"   الاسم: {meal['meal_title']}")
            print(f"   الوصف: {meal['description'][:50]}...")
            print(f"   السعر: {meal['price']} درهم")
            print(f"   التقييم: {meal['rating']} ⭐")
            print(f"   عدد التقييمات: {meal['reviews_count']}")
            print(f"   الـ Score: {meal['score']}")
        
        print("\n" + "=" * 80)


class MeilisearchClient:
    """فئة للتواصل مع Meilisearch"""
    
    def __init__(self, url: str, api_key: str):
        """
        تهيئة العميل
        
        Args:
            url: عنوان Meilisearch
            api_key: مفتاح API
        """
        self.url = url
        self.api_key = api_key
        self.headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json"
        }
    
    def check_connection(self) -> bool:
        """التحقق من الاتصال بـ Meilisearch"""
        try:
            response = requests.get(f"{self.url}/health", headers=self.headers)
            if response.status_code == 200:
                print("✅ تم الاتصال بـ Meilisearch بنجاح")
                return True
            else:
                print(f"❌ خطأ في الاتصال: {response.status_code}")
                return False
        except Exception as e:
            print(f"❌ فشل الاتصال: {e}")
            return False
    
    def create_index(self, index_name: str) -> bool:
        """
        إنشاء فهرس جديد
        
        Args:
            index_name: اسم الفهرس
            
        Returns:
            True إذا نجحت العملية
        """
        try:
            data = {
                "uid": index_name,
                "primaryKey": "id"
            }
            response = requests.post(
                f"{self.url}/indexes",
                headers=self.headers,
                json=data
            )
            if response.status_code in [200, 201, 202]:
                print(f"✅ تم إنشاء الفهرس: {index_name}")
                return True
            else:
                print(f"❌ خطأ في إنشاء الفهرس: {response.text}")
                return False
        except Exception as e:
            print(f"❌ خطأ: {e}")
            return False
    
    def add_documents(self, index_name: str, documents: List[Dict]) -> bool:
        """
        إضافة مستندات إلى الفهرس
        
        Args:
            index_name: اسم الفهرس
            documents: قائمة المستندات
            
        Returns:
            True إذا نجحت العملية
        """
        try:
            response = requests.post(
                f"{self.url}/indexes/{index_name}/documents",
                headers=self.headers,
                json=documents
            )
            if response.status_code in [200, 201, 202]:
                print(f"✅ تم إضافة {len(documents)} وجبة")
                return True
            else:
                print(f"❌ خطأ: {response.text}")
                return False
        except Exception as e:
            print(f"❌ خطأ: {e}")
            return False
    
    def add_documents_in_batches(self, index_name: str, documents: List[Dict], batch_size: int = 1000) -> bool:
        """
        إضافة مستندات على دفعات
        
        Args:
            index_name: اسم الفهرس
            documents: قائمة المستندات
            batch_size: حجم الدفعة
            
        Returns:
            True إذا نجحت العملية
        """
        total_batches = (len(documents) + batch_size - 1) // batch_size
        
        print(f"\n🚀 جاري إضافة {len(documents)} وجبة على {total_batches} دفعة...")
        
        for i in range(0, len(documents), batch_size):
            batch = documents[i:i+batch_size]
            batch_num = (i // batch_size) + 1
            
            if self.add_documents(index_name, batch):
                print(f"   ✅ الدفعة {batch_num}/{total_batches}: {len(batch)} وجبة")
            else:
                print(f"   ❌ فشلت الدفعة {batch_num}")
                return False
        
        print(f"\n✅ تمت إضافة جميع الوجبات بنجاح!")
        return True


def main():
    """الدالة الرئيسية"""
    print("=" * 80)
    print("🍽️  معالج بيانات المطاعم والوجبات")
    print("=" * 80)
    print(f"📅 الوقت: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print()
    
    # ==================== الخطوة 1: قراءة ومعالجة CSV ====================
    print("📖 الخطوة 1: قراءة ومعالجة ملف CSV")
    print("-" * 80)
    
    processor = MealsProcessor(CSV_FILE_PATH)
    meals_data = processor.read_csv()
    
    if not meals_data:
        print("❌ لم يتم قراءة أي بيانات")
        return
    
    # معالجة البيانات
    processed_meals = processor.process_meals(meals_data)
    
    if not processed_meals:
        print("❌ لم يتم معالجة أي بيانات")
        return
    
    # عرض عينة
    processor.display_sample(processed_meals)
    
    # ==================== الخطوة 2: حفظ البيانات ====================
    print("\n💾 الخطوة 2: حفظ البيانات")
    print("-" * 80)
    
    processor.save_to_json(processed_meals, OUTPUT_JSON_FILE)
    
    # ==================== الخطوة 3: إضافة إلى Meilisearch ====================
    print("\n🔗 الخطوة 3: إضافة البيانات إلى Meilisearch")
    print("-" * 80)
    
    client = MeilisearchClient(MEILISEARCH_URL, MEILISEARCH_API_KEY)
    
    # التحقق من الاتصال
    if not client.check_connection():
        print("⚠️  لم يتم الاتصال بـ Meilisearch")
        print("💡 تلميح: تأكد من أن Meilisearch قيد التشغيل")
        print("          أو عدّل إعدادات الاتصال في بداية الملف")
        return
    
    # إنشاء الفهرس وإضافة البيانات
    # ملاحظة: قد تحتاج إلى حذف الفهرس القديم أولاً
    if client.create_index(INDEX_NAME):
        client.add_documents_in_batches(INDEX_NAME, processed_meals, BATCH_SIZE)
    
    print("\n" + "=" * 80)
    print("✅ انتهت المعالجة بنجاح!")
    print("=" * 80)


if __name__ == "__main__":
    main()
