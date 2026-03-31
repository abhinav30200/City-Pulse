import React from 'react';

function Header({ lastUpdated, totalRecords, modelLoaded }) {
  const formatTime = (date) => {
    if (!date) return '--:--:--';
    return date.toLocaleTimeString('en-US', {
      hour: '2-digit',
      minute: '2-digit',
      second: '2-digit',
    });
  };

  return (
    <header style={styles.header}>
      <div style={styles.left}>
        <div style={styles.logo}>
          <span style={styles.logoIcon}>🏙️</span>
          <div>
            <h1 style={styles.title}>CityPulse</h1>
            <p style={styles.subtitle}>Real-Time Traffic Congestion Dashboard</p>
          </div>
        </div>
      </div>
      <div style={styles.right}>
        <div style={styles.statusChip}>
          <span style={{
            ...styles.dot,
            background: modelLoaded ? '#10b981' : '#f59e0b',
            boxShadow: modelLoaded ? '0 0 8px #10b981' : '0 0 8px #f59e0b'
          }} />
          <span style={styles.statusText}>
            {modelLoaded ? 'ML Model Active' : 'Training...'}
          </span>
        </div>
        <div style={styles.metaInfo}>
          <span style={styles.metaLabel}>Last Refresh</span>
          <span style={styles.metaValue}>{formatTime(lastUpdated)}</span>
        </div>
      </div>
    </header>
  );
}

const styles = {
  header: {
    display: 'flex',
    justifyContent: 'space-between',
    alignItems: 'center',
    padding: '0 0 24px 0',
    marginBottom: '8px',
    borderBottom: '1px solid #2d3555',
    flexWrap: 'wrap',
    gap: '16px',
  },
  left: {
    display: 'flex',
    alignItems: 'center',
  },
  logo: {
    display: 'flex',
    alignItems: 'center',
    gap: '14px',
  },
  logoIcon: {
    fontSize: '2.5rem',
    filter: 'drop-shadow(0 0 12px rgba(59, 130, 246, 0.4))',
  },
  title: {
    fontSize: '1.6rem',
    fontWeight: 800,
    background: 'linear-gradient(135deg, #3b82f6, #06b6d4)',
    WebkitBackgroundClip: 'text',
    WebkitTextFillColor: 'transparent',
    lineHeight: 1.2,
  },
  subtitle: {
    fontSize: '0.82rem',
    color: '#9ca3be',
    fontWeight: 400,
  },
  right: {
    display: 'flex',
    alignItems: 'center',
    gap: '20px',
  },
  statusChip: {
    display: 'flex',
    alignItems: 'center',
    gap: '8px',
    background: '#1a1f35',
    border: '1px solid #2d3555',
    borderRadius: '20px',
    padding: '6px 14px',
  },
  dot: {
    width: '8px',
    height: '8px',
    borderRadius: '50%',
    display: 'inline-block',
  },
  statusText: {
    fontSize: '0.78rem',
    fontWeight: 500,
    color: '#f0f2f8',
  },
  metaInfo: {
    display: 'flex',
    flexDirection: 'column',
    alignItems: 'flex-end',
  },
  metaLabel: {
    fontSize: '0.7rem',
    color: '#636b85',
    textTransform: 'uppercase',
    letterSpacing: '0.06em',
  },
  metaValue: {
    fontSize: '0.85rem',
    fontWeight: 600,
    color: '#f0f2f8',
  },
};

export default Header;
