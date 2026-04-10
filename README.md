# Crypto Market Data Pipeline & Analysis Tool

## 📌 Project Overview
This project is a robust backend solution designed to automate the aggregation, transformation, and analysis of historical cryptocurrency data. It processes data for over 1000 cryptocurrencies, covering a 10-year historical period, and prepares it for professional financial analysis and machine learning models.

The system is built with a focus on **Software Architecture** and **Clean Code**, utilizing a modular Pipe-and-Filter approach and several GoF (Gang of Four) design patterns.

## 🏗 Architecture & Design Patterns
The application follows a **Pipe-and-Filter** architectural style to ensure scalability and maintainability:

1.  **Filter 1 (Data Discovery):** Automatically fetches and filters active cryptocurrencies via the CoinGecko API.
2.  **Filter 2 (Historical Retrieval):** Manages asynchronous downloading of 10-year OHLCV data while respecting API rate limits.
3.  **Filter 3 (Data Transformation):** Handles data cleaning, NaN value imputation, and standardization into Pandas DataFrames.

### Implemented Design Patterns:
*   **Strategy Pattern:** Used in the signal generation component to switch between different technical indicators (RSI, MACD, Moving Average).
*   **Factory Method:** Simplifies the creation of complex LSTM (Long Short-Term Memory) models for price prediction.
*   **Facade Pattern:** Provides a simplified interface for the main application to interact with complex background logic.

## 🛠 Tech Stack
*   **Language:** Python
*   **Data Processing:** Pandas, NumPy
*   **API Integration:** REST APIs (CoinGecko)
*   **DevOps:** Docker (Containerization), Azure (Cloud Readiness)
*   **Architecture:** Pipe-and-Filter

## 🚀 Key Features
*   **Automated Data Pipeline:** End-to-end automation from raw API responses to cleaned CSV storage.
*   **Technical Analysis:** Built-in logic for detecting market signals like the "Golden Cross."
*   **Error Handling:** Robust validation to prevent data gaps and duplicates.
*   **Scalability:** Designed to be hosted on Azure and easily extendable with new filters or indicators.

## 📊 Use Cases
*   **For Analysts:** Provides standardized, clean CSV files ready for Excel or Python analysis.
*   **For Developers:** A modular codebase that allows easy integration of new crypto-exchanges or prediction models.
