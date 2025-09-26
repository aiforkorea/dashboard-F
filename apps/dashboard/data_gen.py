# apps/dashboard/data_gen.py
import csv
from datetime import datetime, timedelta
import random
from typing import List
import pandas as pd


# --- 1. 상수 정의 ---
TOTAL_ROWS = 990
ROWS_PER_DAY = 30
TOTAL_DAYS = 33
SERVICE_ID = 1
MODEL_VERSION = '1.0'
PREDICTION_CLASS_OPTIONS = ['setosa', 'versicolor', 'virginica']
FILE_PREDICTION_RESULTS = 'apps/dashboard/prediction_results.txt'
FILE_IRIS_RESULTS = 'apps/dashboard/iris_results.txt'
CSV_DELIMITER = ',' # 🚨 명확성을 위해 쉼표 구분자를 변수로 정의

# --- 2. 데이터 생성 함수 (변경 없음) ---

def generate_unique_iris_data():
    """ 중복되지 않는 꽃잎/꽃받침 길이 조합을 생성합니다. """
    unique_combinations = set()
    all_iris_data = []

    while len(all_iris_data) < TOTAL_ROWS:
        sl = round(random.uniform(4.3, 7.9), 1)
        sw = round(random.uniform(2.0, 4.4), 1)
        pl = round(random.uniform(1.0, 6.9), 1)
        pw = round(random.uniform(0.1, 2.5), 1)

        combination = (sl, sw, pl, pw)

        if combination not in unique_combinations:
            unique_combinations.add(combination)
            all_iris_data.append({
                'sepal_length': sl,
                'sepal_width': sw,
                'petal_length': pl,
                'petal_width': pw,
            })

    return all_iris_data

def generate_full_dataset():
    """ prediction_results와 iris_results에 필요한 전체 데이터를 생성합니다. """
    iris_data = generate_unique_iris_data()
    prediction_results = []
    iris_results = []
    
    start_date = datetime(2025, 9, 23, 10, 0, 0)
    user_ids = [2, 3, 4, 5, 6] 

    current_row_id = 1
    
    for day in range(TOTAL_DAYS):
        current_date = start_date + timedelta(days=day)
        
        start_index = day * ROWS_PER_DAY
        daily_iris_data = iris_data[start_index:start_index + ROWS_PER_DAY]
        
        for i, iris_item in enumerate(daily_iris_data):
            
            # --- 1. PredictionResult 데이터 생성 ---
            user_id = random.choice(user_ids)
            predicted_class = random.choice(PREDICTION_CLASS_OPTIONS)
            confirm_status = random.random() < 0.8 
            confirmed_class_val = predicted_class if confirm_status else None
            
            confirmed_at_val = (current_date + timedelta(hours=random.randint(0, 10), minutes=random.randint(1, 59), seconds=random.randint(1, 59))).strftime('%Y-%m-%d %H:%M:%S.%f') if confirm_status else None
            
            created_at_val = (current_date + timedelta(hours=1, minutes=i*2)).strftime('%Y-%m-%d %H:%M:%S.%f')
            
            pred_row = {
                'id': current_row_id,
                'user_id': user_id,
                'service_id': SERVICE_ID,
                'api_key_id': random.choice([1, None, None, None]),
                'predicted_class': predicted_class,
                'is_deleted': False,
                'model_version': MODEL_VERSION,
                'confirmed_class': confirmed_class_val,
                'confirm': 1 if confirm_status else 0,
                'created_at': created_at_val,
                'confirmed_at': confirmed_at_val,
                'type': 'iris',
            }
            prediction_results.append(pred_row)

            # --- 2. IrisResult 데이터 생성 ---
            iris_row = {
                'id': current_row_id,
                'sepal_length': iris_item['sepal_length'],
                'sepal_width': iris_item['sepal_width'],
                'petal_length': iris_item['petal_length'],
                'petal_width': iris_item['petal_width'],
                'redundancy': random.choice([0, 1]),
            }
            iris_results.append(iris_row)

            current_row_id += 1
            
    return prediction_results, iris_results

# --- 3. 파일 쓰기 함수 (CSV_DELIMITER 사용) ---

def write_data_to_csv(data: List[dict], filename: str, fieldnames: List[str]):
    """
    쉼표(,)로 구분된 CSV 파일을 생성합니다.
    """
    with open(filename, 'w', newline='', encoding='utf-8') as f:
        # 🚨 수정된 부분: CSV_DELIMITER 변수 사용
        writer = csv.DictWriter(f, fieldnames=fieldnames, delimiter=CSV_DELIMITER, extrasaction='ignore', restval='') 
        
        writer.writeheader()
        
        for row in data:
            processed_row = {k: v if v is not None else '' for k, v in row.items()}
            writer.writerow(processed_row)
            
    print(f"✅ 파일 생성 완료: {filename} (총 {len(data)} 행)")

# --- 4. 메인 실행 ---

if __name__ == '__main__':
    
    # 1. 전체 데이터 생성
    pred_data, iris_data = generate_full_dataset()
    
    # 2. prediction_results.txt 파일 생성
    pred_fieldnames = [
        'id', 'user_id', 'service_id', 'api_key_id', 'predicted_class', 
        'is_deleted', 'model_version', 'confirmed_class', 'confirm', 
        'created_at', 'confirmed_at', 'type'
    ]
    write_data_to_csv(pred_data, FILE_PREDICTION_RESULTS, pred_fieldnames)

    # 3. iris_results.txt 파일 생성
    iris_fieldnames = [
        'id', 'sepal_length', 'sepal_width', 'petal_length', 'petal_width', 'redundancy'
    ]
    write_data_to_csv(iris_data, FILE_IRIS_RESULTS, iris_fieldnames)

    print("\n🎉 모든 데이터 파일 생성이 완료되었습니다. 이제 csvupload.py를 실행하여 DB에 삽입할 수 있습니다.")

    