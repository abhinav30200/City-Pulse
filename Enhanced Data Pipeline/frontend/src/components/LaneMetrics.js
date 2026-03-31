import React from 'react';
import {
  BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip,
  ResponsiveContainer, Legend,
} from 'recharts';

function LaneMetrics({ data }) {
  if (!data || data.length === 0) {
    return (
      <div className="no-data">
        <div className="no-data-icon">🛣️</div>
        <p>No lane data available yet.</p>
        <p>Waiting for the streaming pipeline to process data...</p>
      </div>
    );
  }

  const chartData = data.map((item) => ({
    name: `Lane ${item.lane_id}`,
    'Avg Velocity (km/h)': item.avg_velocity,
    'Vehicle Count': item.vehicle_count,
    'Avg Space Headway (m)': item.avg_space_headway,
  }));

  const CustomTooltip = ({ active, payload, label }) => {
    if (!active || !payload?.length) return null;
    return (
      <div style={{
        background: '#1a1f35',
        border: '1px solid #2d3555',
        borderRadius: '8px',
        padding: '12px 16px',
        boxShadow: '0 4px 20px rgba(0,0,0,0.4)',
      }}>
        <p style={{ color: '#f0f2f8', fontWeight: 600, marginBottom: 6 }}>
          {label}
        </p>
        {payload.map((p, i) => (
          <p key={i} style={{ color: p.color, fontSize: '0.82rem', marginBottom: 2 }}>
            {p.name}: {typeof p.value === 'number' ? p.value.toLocaleString() : p.value}
          </p>
        ))}
      </div>
    );
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '24px' }}>
      {/* Velocity by Lane */}
      <div>
        <p style={{ fontSize: '0.78rem', color: '#636b85', marginBottom: 8, fontWeight: 500 }}>
          AVERAGE VELOCITY BY LANE
        </p>
        <ResponsiveContainer width="100%" height={200}>
          <BarChart data={chartData}>
            <CartesianGrid strokeDasharray="3 3" stroke="#2d3555" />
            <XAxis dataKey="name" tick={{ fill: '#9ca3be', fontSize: 12 }} />
            <YAxis tick={{ fill: '#9ca3be', fontSize: 12 }} />
            <Tooltip content={<CustomTooltip />} />
            <Bar
              dataKey="Avg Velocity (km/h)"
              fill="#06b6d4"
              radius={[6, 6, 0, 0]}
              animationDuration={800}
            />
          </BarChart>
        </ResponsiveContainer>
      </div>

      {/* Vehicle Count by Lane */}
      <div>
        <p style={{ fontSize: '0.78rem', color: '#636b85', marginBottom: 8, fontWeight: 500 }}>
          VEHICLE COUNT BY LANE
        </p>
        <ResponsiveContainer width="100%" height={200}>
          <BarChart data={chartData}>
            <CartesianGrid strokeDasharray="3 3" stroke="#2d3555" />
            <XAxis dataKey="name" tick={{ fill: '#9ca3be', fontSize: 12 }} />
            <YAxis tick={{ fill: '#9ca3be', fontSize: 12 }} />
            <Tooltip content={<CustomTooltip />} />
            <Bar
              dataKey="Vehicle Count"
              fill="#8b5cf6"
              radius={[6, 6, 0, 0]}
              animationDuration={800}
            />
          </BarChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}

export default LaneMetrics;
