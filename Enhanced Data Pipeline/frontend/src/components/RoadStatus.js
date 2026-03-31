import React from 'react';

function RoadStatus({ data }) {
  if (!data || data.length === 0) {
    return (
      <div className="no-data">
        <div className="no-data-icon">🏙️</div>
        <p>No road congestion data available yet.</p>
        <p>Waiting for the streaming pipeline to process data...</p>
      </div>
    );
  }

  const getBadgeClass = (level) => {
    switch (level) {
      case 'Low': return 'badge-low';
      case 'Medium': return 'badge-medium';
      case 'High': return 'badge-high';
      default: return 'badge-medium';
    }
  };

  const getCardClass = (level) => {
    switch (level) {
      case 'Low': return 'congestion-low';
      case 'Medium': return 'congestion-medium';
      case 'High': return 'congestion-high';
      default: return 'congestion-medium';
    }
  };

  return (
    <div className="road-grid">
      {data.map((road, index) => (
        <div
          key={index}
          className={`road-card ${getCardClass(road.dominant_congestion)}`}
        >
          <div className="road-name">{road.road_name}</div>
          <div className="road-city">📍 {road.city}</div>

          <span className={`road-badge ${getBadgeClass(road.dominant_congestion)}`}>
            {road.dominant_congestion} Congestion
          </span>

          <div className="road-stats">
            <span>🚗 {road.total_records?.toLocaleString()} records</span>
            {road.congestion_levels && Object.entries(road.congestion_levels).map(([level, stats]) => (
              <span key={level}>
                {level === 'Low' ? '🟢' : level === 'Medium' ? '🟡' : '🔴'}
                {' '}{stats.count?.toLocaleString()}
              </span>
            ))}
          </div>
        </div>
      ))}
    </div>
  );
}

export default RoadStatus;
