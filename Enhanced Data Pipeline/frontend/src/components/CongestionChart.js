import React from 'react';
import {
  PieChart, Pie, Cell, Tooltip, Legend, ResponsiveContainer,
  BarChart, Bar, XAxis, YAxis, CartesianGrid,
} from 'recharts';

const COLORS = {
  Low: '#10b981',
  Medium: '#f59e0b',
  High: '#ef4444',
};

function CongestionChart({ data }) {
  if (!data || data.length === 0) {
    return (
      <div className="no-data">
        <div className="no-data-icon">📊</div>
        <p>No congestion data available yet.</p>
        <p>Waiting for the streaming pipeline to process data...</p>
      </div>
    );
  }

  const pieData = data.map((item) => ({
    name: item.label,
    value: item.count,
    percentage: item.percentage,
  }));

  const barData = data.map((item) => ({
    name: item.label,
    'Avg Velocity': item.avg_velocity,
    'Avg Acceleration': Math.abs(item.avg_acceleration),
  }));

  const CustomTooltip = ({ active, payload }) => {
    if (!active || !payload?.length) return null;
    const d = payload[0].payload;
    return (
      <div style={{
        background: '#1a1f35',
        border: '1px solid #2d3555',
        borderRadius: '8px',
        padding: '12px 16px',
        boxShadow: '0 4px 20px rgba(0,0,0,0.4)',
      }}>
        <p style={{ color: '#f0f2f8', fontWeight: 600, marginBottom: 4 }}>
          {d.name} Congestion
        </p>
        <p style={{ color: '#9ca3be', fontSize: '0.85rem' }}>
          Count: {d.value?.toLocaleString()}
        </p>
        <p style={{ color: '#9ca3be', fontSize: '0.85rem' }}>
          {d.percentage}% of total
        </p>
      </div>
    );
  };

  const renderLabel = ({ name, percentage }) => `${name} ${percentage}%`;

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '24px' }}>
      {/* Pie Chart */}
      <ResponsiveContainer width="100%" height={280}>
        <PieChart>
          <Pie
            data={pieData}
            cx="50%"
            cy="50%"
            innerRadius={65}
            outerRadius={105}
            paddingAngle={4}
            dataKey="value"
            label={renderLabel}
            labelLine={true}
            animationDuration={800}
          >
            {pieData.map((entry) => (
              <Cell
                key={entry.name}
                fill={COLORS[entry.name] || '#8b5cf6'}
                stroke="transparent"
              />
            ))}
          </Pie>
          <Tooltip content={<CustomTooltip />} />
          <Legend
            wrapperStyle={{ fontSize: '0.8rem', color: '#9ca3be' }}
          />
        </PieChart>
      </ResponsiveContainer>

      {/* Velocity Bar Chart */}
      <ResponsiveContainer width="100%" height={200}>
        <BarChart data={barData}>
          <CartesianGrid strokeDasharray="3 3" stroke="#2d3555" />
          <XAxis dataKey="name" tick={{ fill: '#9ca3be', fontSize: 12 }} />
          <YAxis tick={{ fill: '#9ca3be', fontSize: 12 }} />
          <Tooltip
            contentStyle={{
              background: '#1a1f35',
              border: '1px solid #2d3555',
              borderRadius: '8px',
            }}
          />
          <Bar dataKey="Avg Velocity" fill="#3b82f6" radius={[6, 6, 0, 0]} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

export default CongestionChart;
