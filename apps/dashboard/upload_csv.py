# apps/dashboard/upload_csv.py
import os
import csv
import sys 
sys.path.append(os.path.abspath(os.path.join(__file__, "../../..")))
from datetime import datetime
from flask import Flask
from apps.extensions import db
from apps.dbmodels import User, PredictionResult, UserType, UserType, MatchStatus, generate_password_hash
from apps.iris.dbmodels import IrisResult, IrisClassType
from sqlalchemy.orm import make_transient_to_detached # 파일 상단에 추가해야 함

# 현재 파일의 디렉토리
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
# 프로젝트 루트 디렉토리 (dashboard-2)
PROJECT_ROOT = os.path.join(CURRENT_DIR, '..', '..')
# DB 파일 경로
DB_PATH = os.path.join(PROJECT_ROOT, 'instance', 'mydb.sqlite3')

# CSV 파일 경로
PREDICTION_CSV_PATH = os.path.join(CURRENT_DIR, 'prediction_results.txt')
IRIS_CSV_PATH = os.path.join(CURRENT_DIR, 'iris_results.txt')

def create_app():
    """Flask 애플리케이션 및 DB 설정을 위한 헬퍼 함수"""
    app = Flask(__name__, instance_path=os.path.join(PROJECT_ROOT, 'instance'))
    app.config['SQLALCHEMY_DATABASE_URI'] = f'sqlite:///{DB_PATH}'
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
    
    # extensions.py에서 정의된 db 객체를 app에 연결
    db.init_app(app)
    
    # instance 폴더가 없으면 생성
    os.makedirs(os.path.join(PROJECT_ROOT, 'instance'), exist_ok=True)
    
    return app

def upload_users_data(app):
    """사용자 데이터를 DB에 추가하거나 업데이트합니다."""
    # gen_data.py에서 생성된 사용자 데이터 (하드코딩)
    password_input = '1'
    hashed_password = generate_password_hash(password_input)

    users_data = [
        # 전문가 (expert) - id=2
        {'id': 2, 'username': 'kdhong2', 'email': 'kdhong2@example.com', 'password_hash': hashed_password, 'user_type': UserType.EXPERT},
        # 일반 사용자 1 (user) - id=3
        {'id': 3, 'username': 'kdhong3', 'email': 'kdhong3@example.com', 'password_hash': hashed_password, 'user_type': UserType.USER},
        # 일반 사용자 2 (user) - id=4
        {'id': 4, 'username': 'kdhong4', 'email': 'kdhong4@example.com', 'password_hash': hashed_password, 'user_type': UserType.USER},
    ]

    with app.app_context():
        print("--- 사용자 데이터 업로드 시작 ---")
        for data in users_data:
            user = User.query.get(data['id'])
            if user is None:
                # 사용자가 없으면 새로 생성
                new_user = User(
                    id=data['id'],
                    username=data['username'],
                    email=data['email'],
                    password_hash=data['password_hash'],
                    user_type=data['user_type'],
                    is_active=True,
                    is_deleted=False,
                    match_status=MatchStatus.UNASSIGNED,
                    created_at=datetime.now(),
                    updated_at=datetime.now(),
                )
                db.session.add(new_user)
                print(f"새 사용자 추가: ID {new_user.id} ({new_user.email})")
            else:
                # 사용자가 이미 있으면 정보 업데이트 (옵션)
                user.password_hash = data['password_hash']
                user.user_type = data['user_type']
                user.updated_at = datetime.now()
                print(f"기존 사용자 업데이트: ID {user.id} ({user.email})")

        db.session.commit()
        print("사용자 데이터 업로드 완료.")

def upload_csv_data(app, csv_path, model, headers, is_iris=False):
    """CSV 파일의 데이터를 읽어 해당 모델 테이블에 추가합니다."""
    print(f"\n--- {model.__tablename__} 테이블 데이터 업로드 시작: {csv_path} ---")
    
    if not os.path.exists(csv_path):
        print(f"오류: 파일이 존재하지 않습니다. {csv_path}")
        return

    with app.app_context():
        uploaded_count = 0
        with open(csv_path, 'r', newline='', encoding='utf-8') as f:
            reader = csv.reader(f)
            next(reader)  # 헤더 스킵

            with db.session.no_autoflush:  # 플러시를 수동으로 제어
                for row in reader:
                    data = dict(zip(headers, row))
                    
                    # 'NULL' 값 처리 및 타입 변환 (이전과 동일)
                    processed_data = {}
                    for key, value in data.items():
                        if value == 'NULL':
                            processed_data[key] = None
                        elif key in ['id', 'user_id', 'service_id', 'api_key_id', 'confirm', 'is_deleted', 'career_years', 'usage_count', 'daily_limit', 'monthly_limit', 'response_status_code']:
                            try:
                                processed_data[key] = int(value)
                            except (ValueError, TypeError):
                                processed_data[key] = None
                        elif key in ['sepal_length', 'sepal_width', 'petal_length', 'petal_width', 'redundancy']:
                            try:
                                processed_data[key] = float(value)
                            except (ValueError, TypeError):
                                try:
                                    processed_data[key] = int(value)
                                except:
                                    processed_data[key] = None
                        elif key.endswith('_at') or key.endswith('_date') or key.endswith('_timestamp'):
                            if value:
                                try:
                                    processed_data[key] = datetime.strptime(value, '%Y-%m-%d %H:%M:%S.%f')
                                except ValueError:
                                    try:
                                        processed_data[key] = datetime.strptime(value, '%Y-%m-%d %H:%M:%S')
                                    except ValueError:
                                        processed_data[key] = None
                        else:
                            processed_data[key] = value

                    if not is_iris:
                        # [PredictionResult 처리]
                        existing_record = db.session.get(model, processed_data['id'])
                        if existing_record:
                            print(f"경고: ID {processed_data['id']} 레코드가 이미 존재합니다. 스킵합니다.")
                            continue
                        record = model(**processed_data)
                        db.session.add(record)
                        uploaded_count += 1
#
# apps/dashboard/upload_csv.py
import os
import csv
import sys 
sys.path.append(os.path.abspath(os.path.join(__file__, "../../..")))
from datetime import datetime
from flask import Flask
from apps.extensions import db
from apps.dbmodels import User, PredictionResult, UserType, UserType, MatchStatus, generate_password_hash
from apps.iris.dbmodels import IrisResult, IrisClassType

# 현재 파일의 디렉토리
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
# 프로젝트 루트 디렉토리 (dashboard-2)
PROJECT_ROOT = os.path.join(CURRENT_DIR, '..', '..')
# DB 파일 경로
DB_PATH = os.path.join(PROJECT_ROOT, 'instance', 'mydb.sqlite3')

# CSV 파일 경로
PREDICTION_CSV_PATH = os.path.join(CURRENT_DIR, 'prediction_results.txt')
IRIS_CSV_PATH = os.path.join(CURRENT_DIR, 'iris_results.txt')

def create_app():
    """Flask 애플리케이션 및 DB 설정을 위한 헬퍼 함수"""
    app = Flask(__name__, instance_path=os.path.join(PROJECT_ROOT, 'instance'))
    app.config['SQLALCHEMY_DATABASE_URI'] = f'sqlite:///{DB_PATH}'
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
    
    # extensions.py에서 정의된 db 객체를 app에 연결
    db.init_app(app)
    
    # instance 폴더가 없으면 생성
    os.makedirs(os.path.join(PROJECT_ROOT, 'instance'), exist_ok=True)
    
    return app

def upload_users_data(app):
    """사용자 데이터를 DB에 추가하거나 업데이트합니다."""
    # gen_data.py에서 생성된 사용자 데이터 (하드코딩)
    password_input = '1'
    hashed_password = generate_password_hash(password_input)

    users_data = [
        # 전문가 (expert) - id=2
        {'id': 2, 'username': 'kdhong2', 'email': 'kdhong2@example.com', 'password_hash': hashed_password, 'user_type': UserType.EXPERT},
        # 일반 사용자 1 (user) - id=3
        {'id': 3, 'username': 'kdhong3', 'email': 'kdhong3@example.com', 'password_hash': hashed_password, 'user_type': UserType.USER},
        # 일반 사용자 2 (user) - id=4
        {'id': 4, 'username': 'kdhong4', 'email': 'kdhong4@example.com', 'password_hash': hashed_password, 'user_type': UserType.USER},
    ]

    with app.app_context():
        print("--- 사용자 데이터 업로드 시작 ---")
        for data in users_data:
            user = User.query.get(data['id'])
            if user is None:
                # 사용자가 없으면 새로 생성
                new_user = User(
                    id=data['id'],
                    username=data['username'],
                    email=data['email'],
                    password_hash=data['password_hash'],
                    user_type=data['user_type'],
                    is_active=True,
                    is_deleted=False,
                    match_status=MatchStatus.UNASSIGNED,
                    created_at=datetime.now(),
                    updated_at=datetime.now(),
                )
                db.session.add(new_user)
                print(f"새 사용자 추가: ID {new_user.id} ({new_user.email})")
            else:
                # 사용자가 이미 있으면 정보 업데이트 (옵션)
                user.password_hash = data['password_hash']
                user.user_type = data['user_type']
                user.updated_at = datetime.now()
                print(f"기존 사용자 업데이트: ID {user.id} ({user.email})")

        db.session.commit()
        print("사용자 데이터 업로드 완료.")

def upload_csv_data(app, csv_path, model, headers, is_iris=False):
    """CSV 파일의 데이터를 읽어 해당 모델 테이블에 추가합니다."""
    print(f"\n--- {model.__tablename__} 테이블 데이터 업로드 시작: {csv_path} ---")
    
    if not os.path.exists(csv_path):
        print(f"오류: 파일이 존재하지 않습니다. {csv_path}")
        return

    with app.app_context():
        uploaded_count = 0
        with open(csv_path, 'r', newline='', encoding='utf-8') as f:
            reader = csv.reader(f)
            next(reader)  # 헤더 스킵

            with db.session.no_autoflush: 
                for row in reader:
                    data = dict(zip(headers, row))
                    
                    # 'NULL' 값 처리 및 타입 변환
                    processed_data = {}
                    for key, value in data.items():
                        if value == 'NULL':
                            processed_data[key] = None
                        elif key in ['id', 'user_id', 'service_id', 'api_key_id', 'confirm', 'is_deleted', 'career_years', 'usage_count', 'daily_limit', 'monthly_limit', 'response_status_code']:
                            try:
                                processed_data[key] = int(value)
                            except (ValueError, TypeError):
                                processed_data[key] = None
                        elif key in ['sepal_length', 'sepal_width', 'petal_length', 'petal_width', 'redundancy']:
                            try:
                                processed_data[key] = float(value)
                            except (ValueError, TypeError):
                                try:
                                    processed_data[key] = int(value)
                                except:
                                    processed_data[key] = None
                        elif key.endswith('_at') or key.endswith('_date') or key.endswith('_timestamp'):
                            if value:
                                try:
                                    processed_data[key] = datetime.strptime(value, '%Y-%m-%d %H:%M:%S.%f')
                                except ValueError:
                                    try:
                                        processed_data[key] = datetime.strptime(value, '%Y-%m-%d %H:%M:%S')
                                    except ValueError:
                                        processed_data[key] = None
                        else:
                            processed_data[key] = value

                    if not is_iris:
                        # 기존 (부모) insert 로직
                        existing_record = model.query.get(processed_data['id'])
                        if existing_record:
                            print(f"경고: ID {processed_data['id']} 레코드가 이미 존재합니다. 스킵합니다.")
                            continue
                        record = model(**processed_data)
                        db.session.add(record)
                        uploaded_count += 1
                    else:
                        parent_id = processed_data.get('id')
                        parent_record = db.session.get(PredictionResult, parent_id)
                        if not parent_record:
                            print(f"오류: ID {parent_id}에 해당하는 PredictionResult 레코드를 찾을 수 없습니다. (순서 오류 또는 데이터 불일치) 스킵합니다.")
                            continue
                        existing_record = model.query.get(parent_id)
                        if existing_record:
                            # 이미 row 있음 → 값만 업데이트
                            existing_record.sepal_length = processed_data.get('sepal_length')
                            existing_record.sepal_width  = processed_data.get('sepal_width')
                            existing_record.petal_length = processed_data.get('petal_length')
                            existing_record.petal_width  = processed_data.get('petal_width')
                            existing_record.redundancy   = processed_data.get('redundancy')
                            print(f"기존 id {parent_id} iris_results 레코드 업데이트.")
                            uploaded_count += 1
                        else:
                            record = IrisResult(
                                id=parent_id,
                                sepal_length=processed_data.get('sepal_length'),
                                sepal_width=processed_data.get('sepal_width'),
                                petal_length=processed_data.get('petal_length'),
                                petal_width=processed_data.get('petal_width'),
                                redundancy=processed_data.get('redundancy'),
                            )
                            db.session.add(record)
                            uploaded_count += 1

        db.session.commit()
        print(f"총 {uploaded_count}개의 레코드가 성공적으로 추가되었습니다.")
        print(f"업로드 완료: {model.__tablename__}")
        
def main():
    app = create_app()
    
    with app.app_context():
        # 데이터베이스와 테이블 생성 (이미 존재하더라도 문제 없음)
        # Service, APIKey 등 필수 데이터는 이미 존재한다고 가정
        db.create_all()

        print("\n--- 기존 PredictionResult 및 IrisResult 데이터 삭제 ---")
        try:
            db.session.query(IrisResult).delete()
            db.session.query(PredictionResult).delete()
            db.session.commit()
            print("기존 데이터 삭제 완료.")
        except Exception as e:
            db.session.rollback()
            print(f"데이터 삭제 중 오류 발생: {e}")

    # 1. 사용자 데이터 업로드 (ID 2, 3, 4) - PredictionResult의 FK를 위해 필수
    upload_users_data(app)

    # 2. prediction_results.txt 업로드 (부모 테이블에 user_id, service_id 등 필수 필드를 채움)
    prediction_header = [
        "id", "user_id", "service_id", "api_key_id", "predicted_class", "is_deleted",
        "model_version", "confirmed_class", "confirm", "created_at", "confirmed_at", "type"
    ]
    upload_csv_data(app, PREDICTION_CSV_PATH, PredictionResult, prediction_header, is_iris=False)

    # 3. iris_results.txt 업로드 (자식 테이블)
    iris_header = [
        "id", "sepal_length", "sepal_width", "petal_length", "petal_width", "redundancy"
    ]
    # PredictionResult 레코드에 연결하는 자식 레코드 생성
    upload_csv_data(app, IRIS_CSV_PATH, IrisResult, iris_header, is_iris=True) 
    
    print("\n--- 모든 데이터 업로드 작업 완료 ---")

if __name__ == '__main__':
    main()
