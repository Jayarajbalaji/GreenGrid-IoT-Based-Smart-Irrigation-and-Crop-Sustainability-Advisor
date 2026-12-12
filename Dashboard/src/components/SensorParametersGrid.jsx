import React from 'react';
import {
  Droplets,
  Thermometer,
  Zap,
  FlaskConical,
  Layers,
  Leaf,
  Sparkles
} from 'lucide-react';
import { OPTIMAL_RANGES } from '../utils/soilHealth';

export default function SensorParametersGrid({ readings }) {
  const params = [
    {
      key: 'Moisture_Percentage',
      label: 'Soil Moisture',
      icon: Droplets,
      color: 'text-sky-600',
      bgColor: 'bg-sky-50',
      borderColor: 'border-sky-200',
      barColor: 'bg-sky-500',
      value: readings?.Moisture_Percentage ?? '--',
      unit: '%',
      min: OPTIMAL_RANGES.Moisture_Percentage.min,
      max: OPTIMAL_RANGES.Moisture_Percentage.max,
      isOptimal: (val) => val >= 60 && val <= 80
    },
    {
      key: 'Temperature_C',
      label: 'Soil Temperature',
      icon: Thermometer,
      color: 'text-amber-600',
      bgColor: 'bg-amber-50',
      borderColor: 'border-amber-200',
      barColor: 'bg-amber-500',
      value: readings?.Temperature_C ?? '--',
      unit: '°C',
      min: OPTIMAL_RANGES.Temperature_C.min,
      max: OPTIMAL_RANGES.Temperature_C.max,
      isOptimal: (val) => val >= 24 && val <= 32
    },
    {
      key: 'EC_Value',
      label: 'Electrical Cond. (EC)',
      icon: Zap,
      color: 'text-purple-600',
      bgColor: 'bg-purple-50',
      borderColor: 'border-purple-200',
      barColor: 'bg-purple-500',
      value: readings?.EC_Value ?? '--',
      unit: 'mS/cm',
      min: OPTIMAL_RANGES.EC_Value.min,
      max: OPTIMAL_RANGES.EC_Value.max,
      isOptimal: (val) => val <= 1.5
    },
    {
      key: 'pH_Level',
      label: 'Soil pH Level',
      icon: FlaskConical,
      color: 'text-rose-600',
      bgColor: 'bg-rose-50',
      borderColor: 'border-rose-200',
      barColor: 'bg-rose-500',
      value: readings?.pH_Level ?? '--',
      unit: 'pH',
      min: OPTIMAL_RANGES.pH_Level.min,
      max: OPTIMAL_RANGES.pH_Level.max,
      isOptimal: (val) => val >= 5.8 && val <= 7.2
    },
    {
      key: 'Nitrogen_mg_kg',
      label: 'Nitrogen (N)',
      icon: Leaf,
      color: 'text-emerald-600',
      bgColor: 'bg-emerald-50',
      borderColor: 'border-emerald-200',
      barColor: 'bg-emerald-500',
      value: readings?.Nitrogen_mg_kg ?? '--',
      unit: 'mg/kg',
      min: OPTIMAL_RANGES.Nitrogen_mg_kg.min,
      max: OPTIMAL_RANGES.Nitrogen_mg_kg.max,
      isOptimal: (val) => val >= 100
    },
    {
      key: 'Phosphorus_mg_kg',
      label: 'Phosphorus (P)',
      icon: Layers,
      color: 'text-teal-600',
      bgColor: 'bg-teal-50',
      borderColor: 'border-teal-200',
      barColor: 'bg-teal-500',
      value: readings?.Phosphorus_mg_kg ?? '--',
      unit: 'mg/kg',
      min: OPTIMAL_RANGES.Phosphorus_mg_kg.min,
      max: OPTIMAL_RANGES.Phosphorus_mg_kg.max,
      isOptimal: (val) => val >= 20
    },
    {
      key: 'Potassium_mg_kg',
      label: 'Potassium (K)',
      icon: Sparkles,
      color: 'text-orange-600',
      bgColor: 'bg-orange-50',
      borderColor: 'border-orange-200',
      barColor: 'bg-orange-500',
      value: readings?.Potassium_mg_kg ?? '--',
      unit: 'mg/kg',
      min: OPTIMAL_RANGES.Potassium_mg_kg.min,
      max: OPTIMAL_RANGES.Potassium_mg_kg.max,
      isOptimal: (val) => val >= 200
    }
  ];

  return (
    <div>
      <div className="flex items-center justify-between mb-4">
        <div>
          <h2 className="text-lg font-bold text-slate-900 tracking-tight">
            7-in-1 Soil Sensor Telemetry
          </h2>
          <p className="text-xs text-slate-500">
            Real-time Soil Monitoring Parameters
          </p>
        </div>
        <span className="text-xs bg-slate-100 text-slate-600 px-3 py-1 rounded-full font-medium border border-slate-200">
          Optimal Crop Targets
        </span>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 xl:grid-cols-7 gap-4">
        {params.map((p) => {
          const Icon = p.icon;
          const numVal = typeof p.value === 'number' ? p.value : null;
          const optimal = numVal !== null ? p.isOptimal(numVal) : true;

          return (
            <div
              key={p.key}
              className="bg-white rounded-2xl p-4 border border-slate-100 shadow-sm hover:shadow-md transition-all flex flex-col justify-between"
            >
              <div>
                <div className="flex items-center justify-between mb-3">
                  <div
                    className={`w-9 h-9 rounded-xl flex items-center justify-center ${p.bgColor} ${p.color}`}
                  >
                    <Icon className="w-5 h-5" />
                  </div>
                  <span
                    className={`text-[10px] font-bold px-2 py-0.5 rounded-full border ${
                      optimal
                        ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                        : 'bg-amber-50 text-amber-700 border-amber-200'
                    }`}
                  >
                    {optimal ? 'Optimal' : 'Attention'}
                  </span>
                </div>

                <p className="text-xs font-medium text-slate-500 truncate" title={p.label}>
                  {p.label}
                </p>

                <div className="flex items-baseline gap-1 mt-1">
                  <span className="text-2xl font-bold text-slate-900">
                    {numVal !== null ? numVal : '--'}
                  </span>
                  <span className="text-xs font-semibold text-slate-400">
                    {p.unit}
                  </span>
                </div>
              </div>

              <div className="mt-4 pt-3 border-t border-slate-100">
                <div className="flex items-center justify-between text-[11px] text-slate-400 mb-1">
                  <span>Range:</span>
                  <span className="font-semibold text-slate-600">
                    {p.min} - {p.max} {p.unit}
                  </span>
                </div>
                <div className="w-full bg-slate-100 h-1.5 rounded-full overflow-hidden">
                  <div
                    className={`h-full ${p.barColor} transition-all duration-500`}
                    style={{
                      width: `${Math.min(100, Math.max(10, ((numVal || 0) / (p.max * 1.2)) * 100))}%`
                    }}
                  />
                </div>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
