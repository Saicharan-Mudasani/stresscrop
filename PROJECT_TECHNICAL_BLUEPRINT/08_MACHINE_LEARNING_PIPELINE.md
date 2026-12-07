# 08. Machine Learning & Agronomy Pipeline

## 1. Dataset & Training Pipeline (`backened/train_crop_stress.py`)
- **Training Dataset**: `crop_stress_dataset_synthetic_demo.csv` (5,000 rows; synthetic demonstration data, explicitly labelled as synthetic in `model_registry.json` and `assess_data_quality()`).
- **Group-Aware Splitting**: Uses `GroupShuffleSplit(test_size=0.2, random_state=42)` grouped by `field_id` so observations from the same field never leak across train and test sets.
- **Preprocessing (`ColumnTransformer`)**:
  - Numerical pipeline: `SimpleImputer(strategy="median")` -> `StandardScaler()`.
  - Categorical pipeline: `SimpleImputer(strategy="most_frequent")` -> `OneHotEncoder(handle_unknown="ignore")`.
- **Algorithms Benchmarked** (saved in `classification_comparison.csv` & `regression_comparison.csv`):
  - Classifiers (`stress_risk`): SVM (`accuracy: 0.915`, `f1: 0.918`), **Random Forest** (`accuracy: 0.912`, `f1: 0.912`), Logistic Regression (`0.903`), Decision Tree (`0.863`), KNN (`0.878`).
  - Regressors (`stress_index_0_1`): **Random Forest Regressor** (`RMSE: 0.0471`, `R²: 0.8346`), SVR (`R²: 0.8264`), Linear Regression (`0.7541`), KNN (`0.6579`), Decision Tree (`0.6044`).
- **Hyperparameter Tuning**: `GroupKFold` + `GridSearchCV` selects tuned `RandomForestClassifier` (`max_depth=12, min_samples_leaf=1, n_estimators=80`) and `RandomForestRegressor` (`max_depth=12, min_samples_leaf=3, n_estimators=80`), serialized via `joblib.dump()` into `crop_stress_models.joblib`.

## 2. ML Pipeline Diagram

```mermaid
flowchart LR
    IN["21 Field & Weather Inputs"] --> PREP["ColumnTransformer (Median Impute + Scale / Mode Impute + OneHot)"]
    PREP --> RFC["RandomForestClassifier -> stress_risk + class probabilities"]
    PREP --> RFR["RandomForestRegressor -> stress_index (0..1)"]
    RFR --> PRIO["Rule-Based Priority Formula -> score (0..100) & category"]
    IN --> FAO["FAO-56 Water Balance (ETc = ET0 * Kc, Soil FC, 70% Effective Rain, Method Efficiency)"]
    PRIO --> AGR["agronomy_service.py (Multi-Crop Ranking + 100% Water Allocation + Action Plan)"]
    FAO --> AGR
    W["weather_service.py (24h Forecast)"] --> AGR
```

## 3. Genuine ML Predictions vs. Rule-Based / Agronomic Calculations
- **Genuine ML Predictions (`ml_engine.run_stress_prediction`)**:
  - `stress_risk` (`Low`, `Moderate`, `High`, `Very High`) and class probabilities from `RandomForestClassifier`.
  - `stress_index` (`0.0`–`1.0`) from `RandomForestRegressor`.
  - `contributing_factors` derived from Random Forest `feature_importances_` combined with observed feature anomalies.
- **Deterministic / Rule-Based Formulas**:
  - **Irrigation Priority Score (`calculate_irrigation_priority`)**: `100 * (0.72 * stress_index + 0.20 * moisture_deficit + 0.08 * (1 - rainfall_relief))`, binned into `Low`, `Moderate`, `High`, `Critical Priority`.
  - **Water Requirement (`calculate_water_requirement`)**: FAO-56-inspired `ETc = ET0 * Kc(crop, stage)`, soil-specific `field_capacity` & `root_depth_mm`, 70% effective rainfall, and irrigation efficiency (`Drip 0.90`, `Sprinkler 0.75`, `Borewell 0.65`, `Canal 0.60`).
  - **Multi-Crop 100% Allocation (`agronomy_service.compute_water_allocation`)**: Distributes relative farm water shares summing to `100%` across a farmer's plots.

## 4. Controlled Retraining & Rollback (`backened/model_registry.py`)
`retrain_and_evaluate()` trains candidate Random Forest models on uploaded CSVs, checks `f1_weighted >= min_f1` and `R² >= min_r2`, archives bundles in `models_archive/`, updates `model_registry.json`, and hot-reloads `ml_engine.reload_model_bundle()`. `rollback_model()` restores any archived version.
