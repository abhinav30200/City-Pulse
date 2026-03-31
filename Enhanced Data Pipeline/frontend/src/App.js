import React, { useState, useEffect, useCallback } from 'react';
import axios from 'axios';
import './App.css';
import Header from './components/Header';
import CongestionChart from './components/CongestionChart';
import LaneMetrics from './components/LaneMetrics';
import RoadStatus from './components/RoadStatus';

const API_BASE = process.env.REACT_APP_API_URL || 'http://localhost:5000';
const REFRESH_INTERVAL = 10000; // 10 seconds

function App() {
  const [summaryData, setSummaryData] = useState(null);
  const [laneData, setLaneData] = useState(null);
  const [roadData, setRoadData] = useState(null);
  const [metrics, setMetrics] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [lastUpdated, setLastUpdated] = useState(null);

  const fetchData = useCallback(async () => {
    try {
      const [summaryRes, laneRes, roadRes, metricsRes] = await Promise.all([
        axios.get(`${API_BASE}/api/congestion/summary`),
        axios.get(`${API_BASE}/api/congestion/by-lane`),
        axios.get(`${API_BASE}/api/congestion/by-road`),
        axios.get(`${API_BASE}/api/metrics`),
      ]);

      setSummaryData(summaryRes.data);
      setLaneData(laneRes.data);
      setRoadData(roadRes.data);
      setMetrics(metricsRes.data);
      setLastUpdated(new Date());
      setError(null);
    } catch (err) {
      console.error('Failed to fetch data:', err);
      setError('Unable to connect to CityPulse API. Ensure the backend is running.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchData();
    const interval = setInterval(fetchData, REFRESH_INTERVAL);
    return () => clearInterval(interval);
  }, [fetchData]);

  if (loading) {
    return (
      <div className="loading-screen">
        <div className="loading-spinner"></div>
        <h2>Loading CityPulse Dashboard...</h2>
        <p>Connecting to real-time traffic data</p>
      </div>
    );
  }

  return (
    <div className="app">
      <Header
        lastUpdated={lastUpdated}
        totalRecords={metrics?.total_warehouse_records || 0}
        modelLoaded={metrics?.model_loaded || false}
      />

      {error && (
        <div className="error-banner">
          <span className="error-icon">⚠️</span>
          <span>{error}</span>
        </div>
      )}

      {/* KPI Cards */}
      <div className="kpi-row">
        {summaryData?.data?.map((item) => (
          <div key={item.label} className={`kpi-card kpi-${item.label.toLowerCase()}`}>
            <div className="kpi-label">{item.label} Congestion</div>
            <div className="kpi-value">{item.count?.toLocaleString() || 0}</div>
            <div className="kpi-sub">{item.percentage}% of traffic</div>
            <div className="kpi-velocity">Avg Speed: {item.avg_velocity} km/h</div>
          </div>
        ))}
        <div className="kpi-card kpi-total">
          <div className="kpi-label">Total Records</div>
          <div className="kpi-value">{metrics?.total_warehouse_records?.toLocaleString() || 0}</div>
          <div className="kpi-sub">In data warehouse</div>
          <div className="kpi-velocity">Model: {metrics?.model_loaded ? '✅ Active' : '⏳ Training'}</div>
        </div>
      </div>

      {/* Charts Grid */}
      <div className="charts-grid">
        <div className="chart-panel">
          <h3 className="panel-title">
            <span className="panel-icon">📊</span>
            Congestion Level Distribution
          </h3>
          <CongestionChart data={summaryData?.data || []} />
        </div>

        <div className="chart-panel">
          <h3 className="panel-title">
            <span className="panel-icon">🛣️</span>
            Lane Performance Metrics
          </h3>
          <LaneMetrics data={laneData?.data || []} />
        </div>
      </div>

      {/* Road Status */}
      <div className="road-panel">
        <h3 className="panel-title">
          <span className="panel-icon">🏙️</span>
          Road Congestion Status by City
        </h3>
        <RoadStatus data={roadData?.data || []} />
      </div>

      {/* Feature Importance */}
      {metrics?.model_feature_importances && Object.keys(metrics.model_feature_importances).length > 0 && (
        <div className="feature-panel">
          <h3 className="panel-title">
            <span className="panel-icon">🧠</span>
            ML Model — Feature Importances
          </h3>
          <div className="feature-bars">
            {Object.entries(metrics.model_feature_importances)
              .sort(([, a], [, b]) => b - a)
              .map(([feature, importance]) => (
                <div key={feature} className="feature-bar-row">
                  <span className="feature-name">{feature}</span>
                  <div className="feature-bar-track">
                    <div
                      className="feature-bar-fill"
                      style={{ width: `${importance * 100}%` }}
                    />
                  </div>
                  <span className="feature-pct">{(importance * 100).toFixed(1)}%</span>
                </div>
              ))}
          </div>
        </div>
      )}
    </div>
  );
}

export default App;
