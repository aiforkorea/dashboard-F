# apps/dashboard/csvupload.py
import pandas as pd
from datetime import datetime
from apps.dbmodels import User, PredictionResult, db, APIKey, UsageLog, UsageType, Service, Match, UserType, MatchStatus
from apps.iris.dbmodels import IrisResult, LogStatusType, IrisClassType
import os

# --- 1. CSV 파일 경로 설정 ---
PREDICTION_RESULTS_FILE = 'apps/dashboard/prediction_results.txt'
IRIS_RESULTS_FILE = 'apps/dashboard/iris_results.txt'

# --- 2. 데이터 타입 변환 함수 ---
def parse_data_type(key, value):
    """CSV 문자열 값을 DB 컬럼 타입에 맞게 변환합니다."""
    if value is None or pd.isna(value) or (isinstance(value, str) and value.strip() in ['', 'NULL']):
        return None
    # Boolean 타입 변환
    if key in ['is_deleted', 'confirm', 'redundancy']:
        return bool(int(value))
    # Datetime 타입 변환
    if key in ['created_at', 'confirmed_at']:
        try:
            return datetime.fromisoformat(str(value))
        except:
            return None
    # Float 타입 변환
    if key in ['sepal_length', 'sepal_width', 'petal_length', 'petal_width']:
        try:
            return float(value)
        except:
            return None
    # Integer 타입 변환
    if key in ['id', 'user_id', 'service_id', 'api_key_id', 'price']:
        try:
            return int(value)
        except:
            return None
    return value

# --- 3. 데이터 삽입 함수 ---
def insert_data_from_csv():
    """CSV 파일에서 데이터를 읽어 DB에 삽입합니다."""
    try:
        pred_df = pd.read_csv(PREDICTION_RESULTS_FILE, sep=',')
        iris_df = pd.read_csv(IRIS_RESULTS_FILE, sep=',')
    except FileNotFoundError:
        print("파일이 없습니다. 파일 경로와 이름을 확인해주세요.")
        return
    except Exception as e:
        print(f"CSV 파일을 읽는 중 오류 발생: {e}")
        return

    # NaN 값을 None으로 변환
    pred_df = pred_df.where(pd.notna(pred_df), None)
    iris_df = iris_df.where(pd.notna(iris_df), None)

    # id를 키로 하여 prediction_results 데이터를 딕셔너리에 저장
    pred_map = {item['id']: item for item in pred_df.to_dict('records')}

    session = db.session
    try:
        print("데이터 삽입을 시작합니다...")
        for iris_item in iris_df.to_dict('records'):
            pred_item = pred_map.get(iris_item['id'])
            if not pred_item:
                print(f"ID {iris_item['id']}에 해당하는 PredictionResult 데이터가 없습니다. 건너뜁니다.")
                continue
            # 두 딕셔너리 병합
            full_data = {**pred_item, **iris_item}
            # 데이터 타입 변환
            cleaned_data = {key: parse_data_type(key, value) for key, value in full_data.items()}
            # IrisResult 객체 생성 (PredictionResult 필드 + IrisResult 필드)
            iris_result = IrisResult(
                id=cleaned_data.get('id'),
                user_id=cleaned_data.get('user_id'),
                service_id=cleaned_data.get('service_id'),
                api_key_id=cleaned_data.get('api_key_id'),
                predicted_class=cleaned_data.get('predicted_class'),
                is_deleted=cleaned_data.get('is_deleted'),
                model_version=cleaned_data.get('model_version'),
                confirmed_class=cleaned_data.get('confirmed_class'),
                confirm=cleaned_data.get('confirm'),
                created_at=cleaned_data.get('created_at'),
                confirmed_at=cleaned_data.get('confirmed_at'),
                type=cleaned_data.get('type'),
                sepal_length=cleaned_data.get('sepal_length'),
                sepal_width=cleaned_data.get('sepal_width'),
                petal_length=cleaned_data.get('petal_length'),
                petal_width=cleaned_data.get('petal_width'),
                redundancy=cleaned_data.get('redundancy')
            )
            session.add(iris_result)
        session.commit()
        print(f"총 {len(iris_df)}개의 IrisResult 데이터가 성공적으로 삽입되었습니다.")
    except Exception as e:
        session.rollback()
        print(f"데이터 삽입 중 오류 발생: {e}")

# --- 4. 외래키를 위한 더미 데이터 삽입 ---
def insert_dummy_data():
    """외래키 제약을 피하기 위해 최소한의 더미 데이터를 삽입합니다."""
    # User
    for uid in [2, 3, 4, 5, 6]:
        if not db.session.get(User, uid):
            db.session.add(User(id=uid, email=f'dummy{uid}@test.com', password='dummy', user_type='user'))
    # Service
    if not db.session.get(Service, 1):
        db.session.add(Service(
            id=1,
            servicename='Iris Classification',
            description='AI Service for Iris species classification.',
            keywords='iris,flower,classification,ml',
            price=10
        ))
    # APIKey
    if not db.session.get(APIKey, 1):
        db.session.add(APIKey(id=1, key_string='dummyapikeystring1234567890123456', user_id=2))
    db.session.commit()

# --- 5. 메인 실행 ---
if __name__ == '__main__':
    from flask import Flask
    app = Flask(__name__)
    # 실제 환경에서는 apps/extensions.py에서 db, app을 import해야 함
    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///mydb.sqlite3'
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
    db.init_app(app)
    with app.app_context():
        db.drop_all()         # 운영시에는 커멘트 처리 필요
        db.create_all()       # 테이블 생성
        insert_dummy_data()
        insert_data_from_csv()