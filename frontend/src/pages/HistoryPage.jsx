import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Search,
  Calendar,
  Trash2,
  Eye,
  Utensils,
  Camera,
} from 'lucide-react';
import { api } from '../services/api';

export default function HistoryPage() {
  const [meals, setMeals] = useState([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');
  const [mealType, setMealType] = useState('All');
  const [startDate, setStartDate] = useState('');
  const [endDate, setEndDate] = useState('');
  const [error, setError] = useState('');

  const fetchHistory = async (filters = {}) => {
    setLoading(true);
    setError('');
    try {
      const res = await api.getHistory({
        q: filters.q ?? search,
        meal_type: filters.meal_type ?? mealType,
        start_date: filters.start_date ?? startDate,
        end_date: filters.end_date ?? endDate,
      });
      setMeals(res.meals || []);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchHistory();
  }, []);

  const handleFilterSubmit = (e) => {
    e.preventDefault();
    fetchHistory();
  };

  const handleDelete = async (id) => {
    if (!window.confirm('Delete this meal analysis record permanently?')) return;
    try {
      await api.deleteMeal(id);
      setMeals((prev) => prev.filter((m) => m.id !== id));
    } catch (err) {
      setError(err.message);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">Meal History</h1>
          <p className="mt-1 text-sm text-slate-500">
            Search, filter, inspect, and manage your saved nutritional analysis records.
          </p>
        </div>
        <Link to="/analyze" className="btn-primary">
          <Camera className="h-4 w-4" />
          <span>Analyze New Meal</span>
        </Link>
      </div>

      {/* Filters */}
      <form onSubmit={handleFilterSubmit} className="card grid gap-3 p-4 sm:grid-cols-12">
        <div className="relative sm:col-span-4">
          <Search className="pointer-events-none absolute left-3 top-3 h-4 w-4 text-slate-400" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search meal or food item..."
            className="input-field pl-9"
          />
        </div>
        <div className="sm:col-span-2">
          <select
            value={mealType}
            onChange={(e) => setMealType(e.target.value)}
            className="input-field"
          >
            <option value="All">All Types</option>
            <option value="Breakfast">Breakfast</option>
            <option value="Lunch">Lunch</option>
            <option value="Dinner">Dinner</option>
            <option value="Snacks">Snacks</option>
          </select>
        </div>
        <div className="relative sm:col-span-2">
          <Calendar className="pointer-events-none absolute left-3 top-3 h-4 w-4 text-slate-400" />
          <input
            type="date"
            value={startDate}
            onChange={(e) => setStartDate(e.target.value)}
            className="input-field pl-9"
            title="Start date"
          />
        </div>
        <div className="relative sm:col-span-2">
          <Calendar className="pointer-events-none absolute left-3 top-3 h-4 w-4 text-slate-400" />
          <input
            type="date"
            value={endDate}
            onChange={(e) => setEndDate(e.target.value)}
            className="input-field pl-9"
            title="End date"
          />
        </div>
        <div className="flex gap-2 sm:col-span-2">
          <button type="submit" className="btn-primary flex-1">
            Filter
          </button>
          <button
            type="button"
            onClick={() => {
              setSearch('');
              setMealType('All');
              setStartDate('');
              setEndDate('');
              fetchHistory({ q: '', meal_type: 'All', start_date: '', end_date: '' });
            }}
            className="btn-secondary px-3"
          >
            Reset
          </button>
        </div>
      </form>

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
          {error}
        </div>
      )}

      {loading ? (
        <div className="flex h-48 items-center justify-center">
          <div className="h-8 w-8 animate-spin rounded-full border-4 border-brand-200 border-t-brand-600" />
        </div>
      ) : meals.length === 0 ? (
        <div className="card p-10 text-center">
          <Utensils className="mx-auto mb-3 h-10 w-10 text-brand-500" />
          <h3 className="text-base font-semibold text-slate-900">No saved meals found</h3>
          <p className="mt-1 text-xs text-slate-500">
            Analyze a food image to automatically record it in your meal history.
          </p>
        </div>
      ) : (
        <div className="grid gap-4 md:grid-cols-2">
          {meals.map((meal) => (
            <div key={meal.id} className="card flex flex-col justify-between p-4 sm:flex-row sm:gap-4">
              {meal.annotated_image_path || meal.image_path ? (
                <img
                  src={meal.annotated_image_path || meal.image_path}
                  alt={meal.meal_name}
                  className="h-36 w-full shrink-0 rounded-xl object-cover sm:h-32 sm:w-32"
                />
              ) : (
                <div className="flex h-36 w-full shrink-0 flex-col items-center justify-center rounded-xl bg-brand-50 text-brand-700 sm:h-32 sm:w-32">
                  <Utensils className="h-7 w-7" />
                  <span className="mt-1 text-[11px] font-semibold">Text Input</span>
                </div>
              )}
              <div className="mt-3 flex flex-1 flex-col justify-between sm:mt-0">
                <div>
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <h3 className="font-bold text-slate-900">{meal.meal_name}</h3>
                      <p className="text-xs text-slate-500">
                        {meal.meal_type}
                        {meal.dietary_preference && meal.dietary_preference !== 'Other'
                          ? ` • ${meal.dietary_preference}`
                          : ''}
                        {meal.images?.length > 1 ? ` • ${meal.images.length} photos` : ''}
                        {' • '}
                        {new Date(meal.analyzed_at).toLocaleString()}
                      </p>
                    </div>
                    <span className="shrink-0 rounded-full bg-brand-100 px-2.5 py-0.5 text-xs font-bold text-brand-800">
                      {meal.totals?.calories} kcal
                    </span>
                  </div>
                  <p className="mt-2 text-xs text-slate-600">
                    Items:{' '}
                    {(meal.items || [])
                      .map((i) => `${i.food_name} (${i.portion_grams}g × ${i.servings ?? 1})`)
                      .join(', ')}
                  </p>
                  <div className="mt-2 flex flex-wrap gap-3 text-xs font-medium text-slate-600">
                    <span>Protein: {meal.totals?.protein}g</span>
                    <span>Carbs: {meal.totals?.carbs}g</span>
                    <span>Fat: {meal.totals?.fat}g</span>
                  </div>
                </div>

                <div className="mt-3 flex items-center justify-end gap-2 border-t border-slate-100 pt-2.5">
                  <Link to={`/history/${meal.id}`} className="btn-secondary px-3 py-1.5 text-xs">
                    <Eye className="h-3.5 w-3.5" />
                    <span>Detailed Report</span>
                  </Link>
                  <button
                    type="button"
                    onClick={() => handleDelete(meal.id)}
                    className="inline-flex items-center gap-1 rounded-xl border border-rose-200 px-3 py-1.5 text-xs font-semibold text-rose-600 hover:bg-rose-50"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                    <span>Delete</span>
                  </button>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
