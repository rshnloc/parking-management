import React from 'react';

interface KpiCardProps {
  label: string;
  value: string | number;
  subtext?: string;
  icon?: React.ReactNode;
  accentColor?: string;
}

export const KpiCard: React.FC<KpiCardProps> = ({
  label,
  value,
  subtext,
  icon,
  accentColor,
}) => {
  return (
    <div className="kpi-card">
      <div className="kpi-header">
        <span>{label}</span>
        {icon}
      </div>
      <div className="kpi-value" style={accentColor ? { color: accentColor } : undefined}>
        {value}
      </div>
      {subtext && <div className="kpi-sub">{subtext}</div>}
    </div>
  );
};
