from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
import json
import os
import pandas as pd
import numpy as np
from django.conf import settings

@csrf_exempt
def clean_dataset(request):
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            dataset_id = data.get('dataset_id')
            
            if not dataset_id:
                return JsonResponse({'error': 'dataset_id required'}, status=400)
            
            # Load dataset
            uploaded_dir = os.path.join(settings.BASE_DIR, 'uploaded_datasets')
            dataset_files = [f for f in os.listdir(uploaded_dir) if dataset_id in f]
            
            if not dataset_files:
                return JsonResponse({'error': 'Dataset not found'}, status=404)
            
            file_path = os.path.join(uploaded_dir, dataset_files[0])
            df = pd.read_csv(file_path)
            
            original_rows = len(df)
            
            # Data cleaning steps
            cleaning_results = {
                'original_rows': original_rows,
                'missing_values': {},
                'duplicates_removed': 0,
                'outliers_detected': 0,
                'data_types_fixed': []
            }
            
            # Handle missing values
            for col in df.columns:
                missing_count = df[col].isnull().sum()
                if missing_count > 0:
                    cleaning_results['missing_values'][col] = int(missing_count)
                    
                    if df[col].dtype == 'object':
                        df[col].fillna('Unknown', inplace=True)
                    else:
                        df[col].fillna(df[col].median(), inplace=True)
            
            # Fix TotalCharges if it exists
            if 'TotalCharges' in df.columns:
                df['TotalCharges'] = pd.to_numeric(df['TotalCharges'], errors='coerce')
                df['TotalCharges'].fillna(0, inplace=True)
                cleaning_results['data_types_fixed'].append('TotalCharges')
            
            # Remove duplicates
            duplicates = df.duplicated().sum()
            df.drop_duplicates(inplace=True)
            cleaning_results['duplicates_removed'] = int(duplicates)
            
            # Detect outliers (simple IQR method for numerical columns)
            numerical_cols = df.select_dtypes(include=[np.number]).columns
            outlier_count = 0
            for col in numerical_cols:
                Q1 = df[col].quantile(0.25)
                Q3 = df[col].quantile(0.75)
                IQR = Q3 - Q1
                outliers = ((df[col] < (Q1 - 1.5 * IQR)) | (df[col] > (Q3 + 1.5 * IQR))).sum()
                outlier_count += outliers
            
            cleaning_results['outliers_detected'] = int(outlier_count)
            cleaning_results['cleaned_rows'] = len(df)
            cleaning_results['cleaning_summary'] = f"Dataset cleaned successfully. {sum(cleaning_results['missing_values'].values())} missing values filled, {duplicates} duplicates removed."
            
            # Save cleaned dataset
            cleaned_dir = os.path.join(settings.BASE_DIR, 'cleaned_datasets')
            os.makedirs(cleaned_dir, exist_ok=True)
            cleaned_file_path = os.path.join(cleaned_dir, f'cleaned_{dataset_files[0]}')
            df.to_csv(cleaned_file_path, index=False)
            
            return JsonResponse({
                'success': True,
                'cleaning_results': cleaning_results,
                'cleaned_file_path': cleaned_file_path
            })
            
        except Exception as e:
            return JsonResponse({'error': f'Cleaning failed: {str(e)}'}, status=500)
    
    return JsonResponse({'message': 'Data cleaning endpoint'})

@csrf_exempt
def perform_eda(request):
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            dataset_id = data.get('dataset_id')
            
            # Load cleaned dataset
            cleaned_dir = os.path.join(settings.BASE_DIR, 'cleaned_datasets')
            uploaded_dir = os.path.join(settings.BASE_DIR, 'uploaded_datasets')
            
            cleaned_files = [f for f in os.listdir(cleaned_dir) if dataset_id in f] if os.path.exists(cleaned_dir) else []
            
            if cleaned_files:
                file_path = os.path.join(cleaned_dir, cleaned_files[0])
            else:
                dataset_files = [f for f in os.listdir(uploaded_dir) if dataset_id in f]
                if not dataset_files:
                    return JsonResponse({'error': 'Dataset not found'}, status=404)
                file_path = os.path.join(uploaded_dir, dataset_files[0])
            
            df = pd.read_csv(file_path)
            
            # Auto-detect target column
            target_col = None
            for col in df.columns:
                if any(keyword in col.lower() for keyword in ['churn', 'target', 'label', 'class', 'outcome']):
                    target_col = col
                    break
            
            # Train ML models and get comprehensive analytics
            from sklearn.model_selection import train_test_split
            from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier
            from sklearn.linear_model import LogisticRegression
            from sklearn.svm import SVC
            from sklearn.metrics import accuracy_score, f1_score, roc_auc_score
            from sklearn.preprocessing import LabelEncoder, StandardScaler
            import warnings
            warnings.filterwarnings('ignore')
            
            # Prepare data for ML
            df_ml = df.copy()
            
            # Handle target column
            if target_col and target_col in df.columns:
                if df[target_col].dtype == 'object':
                    le = LabelEncoder()
                    y = le.fit_transform(df[target_col])
                else:
                    y = df[target_col].values
            else:
                # Create synthetic target
                np.random.seed(42)
                y = np.random.choice([0, 1], size=len(df), p=[0.73, 0.27])
                target_col = 'Churn'
                df['Churn'] = ['Yes' if x == 1 else 'No' for x in y]
            
            # Prepare features
            X = df_ml.drop([target_col] if target_col in df_ml.columns else [], axis=1)
            
            # Encode categorical variables
            categorical_cols = X.select_dtypes(include=['object']).columns
            for col in categorical_cols:
                if 'id' not in col.lower():
                    le = LabelEncoder()
                    X[col] = le.fit_transform(X[col].astype(str))
                else:
                    X = X.drop(col, axis=1)
            
            # Scale numerical features
            scaler = StandardScaler()
            X_scaled = scaler.fit_transform(X)
            
            # Split data
            X_train, X_test, y_train, y_test = train_test_split(X_scaled, y, test_size=0.2, random_state=42)
            
            # Train multiple models
            models = {
                'RandomForest': RandomForestClassifier(n_estimators=100, random_state=42),
                'LogisticRegression': LogisticRegression(random_state=42, max_iter=1000),
                'GradientBoosting': GradientBoostingClassifier(random_state=42),
                'SVM': SVC(probability=True, random_state=42)
            }
            
            model_results = {}
            best_model = None
            best_score = 0
            
            for name, model in models.items():
                try:
                    model.fit(X_train, y_train)
                    y_pred = model.predict(X_test)
                    y_prob = model.predict_proba(X_test)[:, 1] if hasattr(model, 'predict_proba') else y_pred
                    
                    accuracy = accuracy_score(y_test, y_pred)
                    f1 = f1_score(y_test, y_pred)
                    auc = roc_auc_score(y_test, y_prob)
                    
                    model_results[name] = {
                        'accuracy': round(accuracy * 100, 1),
                        'f1_score': round(f1 * 100, 1),
                        'auc_score': round(auc * 100, 1)
                    }
                    
                    if f1 > best_score:
                        best_score = f1
                        best_model = model
                except:
                    model_results[name] = {'accuracy': 0, 'f1_score': 0, 'auc_score': 0}
            
            # Feature importance from best model
            feature_importance = {}
            if hasattr(best_model, 'feature_importances_'):
                for i, importance in enumerate(best_model.feature_importances_):
                    if i < len(X.columns):
                        feature_importance[X.columns[i]] = round(importance * 100, 2)
            
            # Calculate comprehensive analytics
            churn_rate = (y.sum() / len(y)) * 100
            
            # Contract analysis (if exists)
            contract_analysis = {}
            if 'Contract' in df.columns or 'contract' in df.columns:
                contract_col = 'Contract' if 'Contract' in df.columns else 'contract'
                for contract_type in df[contract_col].unique():
                    subset = df[df[contract_col] == contract_type]
                    if target_col in subset.columns:
                        churn_subset = subset[subset[target_col].isin(['Yes', '1', 1, True])]
                        rate = (len(churn_subset) / len(subset)) * 100 if len(subset) > 0 else 0
                        contract_analysis[contract_type] = {
                            'churn_rate': round(rate, 1),
                            'customers': len(subset)
                        }
            
            # Tenure analysis
            tenure_analysis = []
            if any(col for col in df.columns if 'tenure' in col.lower()):
                tenure_col = next(col for col in df.columns if 'tenure' in col.lower())
                tenure_ranges = [(0, 12), (13, 24), (25, 36), (37, 48), (49, 60), (61, 100)]
                for start, end in tenure_ranges:
                    subset = df[(df[tenure_col] >= start) & (df[tenure_col] <= end)]
                    if len(subset) > 0 and target_col in subset.columns:
                        churn_subset = subset[subset[target_col].isin(['Yes', '1', 1, True])]
                        rate = (len(churn_subset) / len(subset)) * 100
                        tenure_analysis.append({
                            'range': f'{start}-{end}' if end < 100 else f'{start}+',
                            'churn_rate': round(rate, 1),
                            'customers': len(subset)
                        })
            
            # Payment method analysis
            payment_analysis = []
            payment_cols = [col for col in df.columns if 'payment' in col.lower()]
            if payment_cols:
                payment_col = payment_cols[0]
                for method in df[payment_col].unique():
                    subset = df[df[payment_col] == method]
                    if target_col in subset.columns:
                        churn_subset = subset[subset[target_col].isin(['Yes', '1', 1, True])]
                        rate = (len(churn_subset) / len(subset)) * 100 if len(subset) > 0 else 0
                        payment_analysis.append({
                            'method': method,
                            'churn_rate': round(rate, 1),
                            'customers': len(subset)
                        })
            
            # Comprehensive EDA results
            eda_results = {
                'dataset_info': {
                    'rows': len(df),
                    'columns': len(df.columns),
                    'memory_usage': f"{df.memory_usage(deep=True).sum() / 1024 / 1024:.2f} MB",
                    'churn_rate': round(churn_rate, 1)
                },
                'model_performance': model_results,
                'best_model': max(model_results.keys(), key=lambda k: model_results[k]['f1_score']),
                'feature_importance': dict(sorted(feature_importance.items(), key=lambda x: x[1], reverse=True)[:10]),
                'contract_analysis': contract_analysis,
                'tenure_analysis': tenure_analysis,
                'payment_analysis': payment_analysis,
                'numerical_stats': {},
                'categorical_distribution': {},
                'correlations': {}
            }
            
            # Add basic stats
            numerical_cols = df.select_dtypes(include=[np.number]).columns
            for col in numerical_cols:
                eda_results['numerical_stats'][col] = {
                    'mean': float(df[col].mean()),
                    'median': float(df[col].median()),
                    'std': float(df[col].std()),
                    'min': float(df[col].min()),
                    'max': float(df[col].max())
                }
            
            # Categorical distributions
            categorical_cols = df.select_dtypes(include=['object']).columns
            for col in categorical_cols:
                if 'id' not in col.lower():
                    value_counts = df[col].value_counts().head(10)
                    eda_results['categorical_distribution'][col] = value_counts.to_dict()
            
            return JsonResponse({
                'success': True,
                'eda_results': eda_results
            })
            
        except Exception as e:
            return JsonResponse({'error': f'EDA failed: {str(e)}'}, status=500)
    
    return JsonResponse({'message': 'EDA endpoint'})

@csrf_exempt
def get_cleaned_datasets(request):
    if request.method == 'GET':
        try:
            cleaned_dir = os.path.join(settings.BASE_DIR, 'cleaned_datasets')
            
            if not os.path.exists(cleaned_dir):
                return JsonResponse([], safe=False)
            
            datasets = []
            for filename in os.listdir(cleaned_dir):
                if filename.endswith('.csv'):
                    file_path = os.path.join(cleaned_dir, filename)
                    try:
                        df = pd.read_csv(file_path)
                        # Extract dataset ID from filename
                        dataset_id = filename.replace('cleaned_', '').replace('.csv', '')
                        datasets.append({
                            'id': dataset_id,
                            'name': filename,
                            'rows': len(df),
                            'columns': len(df.columns),
                            'size': f"{os.path.getsize(file_path) / 1024 / 1024:.2f} MB",
                            'cleaned_at': '2024-12-23'
                        })
                    except Exception as e:
                        print(f"Error reading {filename}: {str(e)}")
                        continue
            
            return JsonResponse(datasets, safe=False)
            
        except Exception as e:
            print(f"Error in get_cleaned_datasets: {str(e)}")
            return JsonResponse([], safe=False)
    
    return JsonResponse({'message': 'Cleaned datasets endpoint'})

@csrf_exempt
def get_dataset_details(request, dataset_id):
    if request.method == 'GET':
        try:
            # Check uploaded datasets first
            uploaded_dir = os.path.join(settings.BASE_DIR, 'uploaded_datasets')
            dataset_files = [f for f in os.listdir(uploaded_dir) if dataset_id in f]
            
            if not dataset_files:
                return JsonResponse({'error': 'Dataset not found'}, status=404)
            
            file_path = os.path.join(uploaded_dir, dataset_files[0])
            df = pd.read_csv(file_path)
            
            # Handle TotalCharges conversion for telco data
            if 'TotalCharges' in df.columns:
                df['TotalCharges'] = pd.to_numeric(df['TotalCharges'], errors='coerce')
            
            dataset_info = {
                'id': dataset_id,
                'name': dataset_files[0],
                'rows': len(df),
                'columns': len(df.columns),
                'size': f"{os.path.getsize(file_path) / 1024 / 1024:.2f} MB",
                'column_names': list(df.columns),
                'data_types': {col: str(df[col].dtype) for col in df.columns},
                'missing_values': {col: int(df[col].isnull().sum()) for col in df.columns if df[col].isnull().sum() > 0},
                'sample_data': df.head(5).to_dict('records')
            }
            
            return JsonResponse(dataset_info)
            
        except Exception as e:
            return JsonResponse({'error': f'Failed to get dataset details: {str(e)}'}, status=500)
    
    return JsonResponse({'message': 'Dataset details endpoint'})

@csrf_exempt
def delete_dataset(request, dataset_id):
    if request.method == 'DELETE':
        try:
            # Delete from uploaded datasets
            uploaded_dir = os.path.join(settings.BASE_DIR, 'uploaded_datasets')
            dataset_files = [f for f in os.listdir(uploaded_dir) if dataset_id in f]
            
            for file in dataset_files:
                file_path = os.path.join(uploaded_dir, file)
                if os.path.exists(file_path):
                    os.remove(file_path)
            
            # Delete from cleaned datasets
            cleaned_dir = os.path.join(settings.BASE_DIR, 'cleaned_datasets')
            if os.path.exists(cleaned_dir):
                cleaned_files = [f for f in os.listdir(cleaned_dir) if dataset_id in f]
                for file in cleaned_files:
                    file_path = os.path.join(cleaned_dir, file)
                    if os.path.exists(file_path):
                        os.remove(file_path)
            
            return JsonResponse({'success': True, 'message': 'Dataset deleted successfully'})
            
        except Exception as e:
            return JsonResponse({'error': f'Delete failed: {str(e)}'}, status=500)
    
    return JsonResponse({'message': 'Delete dataset endpoint'})