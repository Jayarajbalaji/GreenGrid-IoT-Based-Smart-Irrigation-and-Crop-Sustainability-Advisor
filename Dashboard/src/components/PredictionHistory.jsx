
import React, { useMemo, useState } from 'react';
import {
  History,
  Search,
  Brain,
  Activity,
  CheckCircle,
  AlertTriangle,
  Clock,
  ChevronDown
} from 'lucide-react';

export default function PredictionHistory({ predictions = [] }) {
  const [search, setSearch] = useState('');
  const [selectedCondition, setSelectedCondition] = useState('All');
  const [expandedId, setExpandedId] = useState(null);

  // Pagination states
  const [pageSize, setPageSize] = useState(5);
  const [currentPage, setCurrentPage] = useState(1);

  // Available prediction categories
  const conditions = useMemo(() => {
    const unique = [
      ...new Set(
        predictions.map((item) => item.prediction).filter(Boolean)
      )
    ];

    return ['All', ...unique.sort()];
  }, [predictions]);

  // Filter and search prediction history
  const filteredPredictions = useMemo(() => {
    return predictions.filter((item) => {
      const matchesCondition =
        selectedCondition === 'All' ||
        item.prediction === selectedCondition;

      const matchesSearch =
        item.prediction
          ?.toLowerCase()
          .replace(/_/g, ' ')
          .includes(search.toLowerCase()) ||
        item.device_id?.toLowerCase().includes(search.toLowerCase());

      return matchesCondition && matchesSearch;
    });
  }, [predictions, selectedCondition, search]);

  // Pagination calculations
  const totalPredictions = predictions.length;
  const totalFiltered = filteredPredictions.length;

  const totalPages = Math.max(
    1,
    Math.ceil(totalFiltered / pageSize)
  );

  const safePage = Math.min(currentPage, totalPages);

  const startIndex = (safePage - 1) * pageSize;
  const endIndex = Math.min(
    startIndex + pageSize,
    totalFiltered
  );

  const paginatedPredictions = filteredPredictions.slice(
    startIndex,
    endIndex
  );

  // Analytics
  const healthyCount = predictions.filter(
    (item) => item.prediction === 'Healthy'
  ).length;

  const affectedCount = totalPredictions - healthyCount;

  const averageConfidence = totalPredictions
    ? predictions.reduce(
        (sum, item) => sum + (Number(item.confidence) || 0),
        0
      ) / totalPredictions
    : 0;

  const formatDate = (timestamp) => {
    if (!timestamp) return 'Unknown time';

    const date = new Date(timestamp);

    if (Number.isNaN(date.getTime())) {
      return 'Invalid date';
    }

    return date.toLocaleString();
  };

  const getConditionStyle = (condition) => {
    if (condition === 'Healthy') {
      return 'bg-emerald-50 text-emerald-700 border-emerald-200';
    }

    return 'bg-amber-50 text-amber-700 border-amber-200';
  };

  return (
    <div className="space-y-6">

      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <div className="flex items-center gap-2">
            <History className="w-5 h-5 text-indigo-600" />

            <h2 className="text-lg font-bold text-slate-900">
              AI Prediction History
            </h2>
          </div>

          <p className="text-xs text-slate-500 mt-1">
            Historical soil diagnosis records from Firebase Realtime Database
          </p>
        </div>

        <span className="text-xs font-semibold px-3 py-1.5 bg-indigo-50 text-indigo-700 rounded-lg">
          Latest {totalPredictions} Records
        </span>
      </div>

      {/* Analytics Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">

        <div className="bg-white rounded-xl p-5 border border-slate-100 shadow-sm">
          <div className="flex items-center justify-between">
            <span className="text-xs text-slate-500 font-medium">
              Total Predictions
            </span>

            <Brain className="w-5 h-5 text-indigo-500" />
          </div>

          <p className="text-2xl font-bold text-slate-900 mt-3">
            {totalPredictions}
          </p>

          <p className="text-xs text-slate-400 mt-1">
            Available history records
          </p>
        </div>

        <div className="bg-white rounded-xl p-5 border border-slate-100 shadow-sm">
          <div className="flex items-center justify-between">
            <span className="text-xs text-slate-500 font-medium">
              Healthy Predictions
            </span>

            <CheckCircle className="w-5 h-5 text-emerald-500" />
          </div>

          <p className="text-2xl font-bold text-emerald-600 mt-3">
            {healthyCount}
          </p>

          <p className="text-xs text-slate-400 mt-1">
            Predicted healthy conditions
          </p>
        </div>

        <div className="bg-white rounded-xl p-5 border border-slate-100 shadow-sm">
          <div className="flex items-center justify-between">
            <span className="text-xs text-slate-500 font-medium">
              Other Predictions
            </span>

            <AlertTriangle className="w-5 h-5 text-amber-500" />
          </div>

          <p className="text-2xl font-bold text-amber-600 mt-3">
            {affectedCount}
          </p>

          <p className="text-xs text-slate-400 mt-1">
            Non-healthy predicted conditions
          </p>
        </div>

        <div className="bg-white rounded-xl p-5 border border-slate-100 shadow-sm">
          <div className="flex items-center justify-between">
            <span className="text-xs text-slate-500 font-medium">
              Average Confidence
            </span>

            <Activity className="w-5 h-5 text-sky-500" />
          </div>

          <p className="text-2xl font-bold text-sky-600 mt-3">
            {averageConfidence.toFixed(2)}%
          </p>

          <p className="text-xs text-slate-400 mt-1">
            Average model probability
          </p>
        </div>

      </div>

      {/* Prediction History Table */}
      <div className="bg-white rounded-2xl border border-slate-100 shadow-sm overflow-hidden">

        {/* Search and Filter */}
        <div className="p-5 border-b border-slate-100">
          <div className="flex flex-col md:flex-row gap-3">

            <div className="relative flex-1">

              <input
                type="text"
                placeholder="     Search soil condition or device..."
                value={search}
                onChange={(e) => {
                  setSearch(e.target.value);
                  setCurrentPage(1);
                }}
                className="w-full pl-10 pr-4 py-2.5 text-sm border border-slate-200 rounded-lg outline-none focus:ring-2 focus:ring-indigo-100 focus:border-indigo-400"
              />
            </div>

            <div className="relative">
              <select
                value={selectedCondition}
                onChange={(e) => {
                  setSelectedCondition(e.target.value);
                  setCurrentPage(1);
                }}
                className="w-full md:w-56 appearance-none px-4 py-2.5 pr-10 text-sm border border-slate-200 rounded-lg bg-white outline-none focus:ring-2 focus:ring-indigo-100"
              >
                {conditions.map((condition) => (
                  <option key={condition} value={condition}>
                    {condition === 'All'
                      ? 'All Conditions'
                      : condition.replace(/_/g, ' ')}
                  </option>
                ))}
              </select>

            </div>

          </div>
        </div>

        {/* Table */}
        <div className="overflow-x-auto">

          <table className="w-full text-left">

            <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
              <tr>
                <th className="px-5 py-4 font-semibold">Prediction</th>
                <th className="px-5 py-4 font-semibold">Confidence</th>
                <th className="px-5 py-4 font-semibold">Soil Health</th>
                <th className="px-5 py-4 font-semibold">Device</th>
                <th className="px-5 py-4 font-semibold">Date & Time</th>
                <th className="px-5 py-4 font-semibold">Details</th>
              </tr>
            </thead>

            <tbody className="divide-y divide-slate-100">

              {paginatedPredictions.map((item) => (
                <React.Fragment key={item.id}>

                  <tr className="hover:bg-slate-50 transition-colors">

                    <td className="px-5 py-4">
                      <span className={`inline-flex px-2.5 py-1 rounded-full border text-xs font-semibold ${getConditionStyle(item.prediction)}`}>
                        {item.prediction.replace(/_/g, ' ')}
                      </span>
                    </td>

                    <td className="px-5 py-4">
                      <span className="text-sm font-bold text-indigo-600">
                        {Number(item.confidence || 0).toFixed(2)}%
                      </span>
                    </td>

                    <td className="px-5 py-4">
                      <p className="text-sm font-semibold text-slate-800">
                        {item.soil_health_score}/100
                      </p>

                      <p className="text-xs text-slate-400">
                        {item.soil_health_status}
                      </p>
                    </td>

                    <td className="px-5 py-4">
                      <span className="text-xs font-mono text-slate-600">
                        {item.device_id}
                      </span>
                    </td>

                    <td className="px-5 py-4">
                      <div className="flex items-center gap-1.5 text-xs text-slate-500">
                        <Clock className="w-3.5 h-3.5" />
                        {formatDate(item.timestamp)}
                      </div>
                    </td>

                    <td className="px-5 py-4">
                      <button
                        onClick={() =>
                          setExpandedId(
                            expandedId === item.id ? null : item.id
                          )
                        }
                        className="text-xs font-semibold text-indigo-600 hover:text-indigo-800"
                      >
                        {expandedId === item.id ? 'Hide' : 'View Details'}
                      </button>
                    </td>

                  </tr>

                  {/* Expanded Details */}
                  {expandedId === item.id && (
                    <tr className="bg-slate-50">
                      <td colSpan="6" className="px-5 py-5">

                        <div className="space-y-4">

                          <div>
                            <h4 className="text-sm font-bold text-slate-800 mb-3">
                              Seven Sensor Parameters
                            </h4>

                            <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-7 gap-3">

                              {[
                                ['Moisture', 'Moisture_Percentage', '%'],
                                ['Temperature', 'Temperature_C', '°C'],
                                ['EC', 'EC_Value', 'mS/cm'],
                                ['pH', 'pH_Level', ''],
                                ['Nitrogen', 'Nitrogen_mg_kg', 'mg/kg'],
                                ['Phosphorus', 'Phosphorus_mg_kg', 'mg/kg'],
                                ['Potassium', 'Potassium_mg_kg', 'mg/kg']
                              ].map(([label, key, unit]) => (
                                <div
                                  key={key}
                                  className="bg-white rounded-lg border border-slate-200 p-3"
                                >
                                  <p className="text-xs text-slate-400">
                                    {label}
                                  </p>

                                  <p className="text-sm font-bold text-slate-800 mt-1">
                                    {item.sensor_readings?.[key] ?? '--'} {unit}
                                  </p>
                                </div>
                              ))}

                            </div>
                          </div>

                          <div className="bg-white rounded-lg border border-slate-200 p-4">
                            <h4 className="text-sm font-bold text-slate-800 mb-2">
                              Farming Recommendation
                            </h4>

                            <p className="text-sm text-slate-600">
                              {item.recommendation}
                            </p>
                          </div>

                          {item.top_predictions?.length > 0 && (
                            <div className="bg-white rounded-lg border border-slate-200 p-4">
                              <h4 className="text-sm font-bold text-slate-800 mb-3">
                                Top AI Predictions
                              </h4>

                              <div className="space-y-2">
                                {item.top_predictions.map((top, index) => (
                                  <div
                                    key={`${top.condition}-${index}`}
                                    className="flex items-center justify-between text-sm"
                                  >
                                    <span className="text-slate-600">
                                      {top.condition.replace(/_/g, ' ')}
                                    </span>

                                    <span className="font-semibold text-indigo-600">
                                      {Number(top.probability).toFixed(2)}%
                                    </span>
                                  </div>
                                ))}
                              </div>
                            </div>
                          )}

                        </div>

                      </td>
                    </tr>
                  )}

                </React.Fragment>
              ))}

              {filteredPredictions.length === 0 && (
                <tr>
                  <td colSpan="6" className="px-5 py-12 text-center">
                    <History className="w-8 h-8 text-slate-300 mx-auto mb-2" />

                    <p className="text-sm font-semibold text-slate-600">
                      No prediction records found
                    </p>

                    <p className="text-xs text-slate-400 mt-1">
                      New prediction records will appear here when sensor readings are processed.
                    </p>
                  </td>
                </tr>
              )}

            </tbody>
          </table>

        </div>

        {/* Pagination Footer */}
        <div className="flex flex-col sm:flex-row items-center justify-between gap-4 px-5 py-4 border-t border-slate-100">

          {/* Records Per Page */}
          <div className="flex items-center gap-2">
            <span className="text-sm text-slate-500 whitespace-nowrap">
              Records per page:
            </span>

            <select
              value={pageSize}
              onChange={(e) => {
                setPageSize(Number(e.target.value));
                setCurrentPage(1);
                setExpandedId(null);
              }}
              className="h-9 px-3 pr-8 border border-slate-200 rounded-lg bg-white text-sm text-slate-700 outline-none focus:border-indigo-400"
            >
              {[10, 20, 50, 100].map((size) => (
                <option key={size} value={size}>
                  {size}
                </option>
              ))}
            </select>
          </div>

          {/* Record Count */}
          <p className="text-sm text-slate-500">
            Showing {totalFiltered === 0 ? 0 : startIndex + 1}
            –{endIndex} of {totalFiltered} records
          </p>

          {/* Previous / Next */}
          <div className="flex items-center gap-2">

            <button
              type="button"
              disabled={safePage === 1}
              onClick={() => {
                setCurrentPage((prev) => Math.max(1, prev - 1));
                setExpandedId(null);
              }}
              className="px-3 py-2 text-sm border border-slate-200 rounded-lg disabled:opacity-40 disabled:cursor-not-allowed hover:bg-slate-50"
            >
              Previous
            </button>

            <span className="text-sm font-medium text-slate-600 px-2 whitespace-nowrap">
              Page {safePage} of {totalPages}
            </span>

            <button
              type="button"
              disabled={safePage >= totalPages}
              onClick={() => {
                setCurrentPage((prev) =>
                  Math.min(totalPages, prev + 1)
                );
                setExpandedId(null);
              }}
              className="px-3 py-2 text-sm border border-slate-200 rounded-lg disabled:opacity-40 disabled:cursor-not-allowed hover:bg-slate-50"
            >
              Next
            </button>

          </div>

        </div>


      </div>

    </div>
  );
}
