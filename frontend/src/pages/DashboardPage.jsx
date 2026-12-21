import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Camera,
  Flame,
  Beef,
  Wheat,
  Droplets,
  Utensils,
  ArrowRight,
  Clock,
} from 'lucide-react';
import { useAuth } from '../hooks/useAuth';
import { api } from '../services/api';
import { WeeklyCalorieChart } from '../components/NutritionCharts';

export default function DashboardPage() {
  const { user } = useAuth();
  const [daily, setDaily] = useState(null);
  const [weekly, setWeekly] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    Promise.all([api.getDailyNutrition(), api.getWeeklyNutrition()])
      .then(([dRes, wRes]) => {
        setDaily(dRes);
        setWeekly(wRes);
      })
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return (
      <div className="flex h-64 items-center justify-center">
        <div className="h-8 w-8 animate-spin rounded-full border-4 border-brand-200 border-t-brand-600" />
      </div>
    );
  }

  const totals = daily?.totals || { calories: 0, protein: 0, carbs: 0, fat: 0 };
  const recentMeals = weekly?.recent_meals || [];

  const statCards = [
    {
      label: 'Total Meals Analyzed',
      value: daily?.total_meals_all_time ?? 0,
      unit: 'meals',
      icon: Utensils,
      color: 'bg-brand-50 text-brand-700',
    },
    {
      label: "Today's Calories",
      value: totals.calories,
      unit: 'kcal',
      icon: Flame,
      color: 'bg-emerald-50 text-emerald-700',
    },
    {
      label: "Today's Protein",
      value: totals.protein,
      unit: 'g',
      icon: Beef,
      color: 'bg-teal-50 text-teal-700',
    },
    {
      label: "Today's Carbs",
      value: totals.carbs,
      unit: 'g',
      icon: Wheat,
      color: 'bg-sky-50 text-sky-700',
    },
    {
      label: "Today's Fats",
      value: totals.fat,
      unit: 'g',
      icon: Droplets,
      color: 'bg-amber-50 text-amber-700',
    },
  ];

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">
            Welcome back, {user?.full_name}
          </h1>
          <p className="mt-1 text-sm text-slate-500">
            Track multi-food meal analyses, portion estimates, and daily nutritional totals.
          </p>
        </div>
        <Link to="/analyze" className="btn-primary px-5 py-3">
          <Camera className="h-4.5 w-4.5" />
          <span>Analyze Food</span>
        </Link>
      </div>

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
          {error}
        </div>
      )}

      {/* KPI Cards */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
        {statCards.map(({ label, value, unit, icon: Icon, color }) => (
          <div key={label} className="card p-5">
            <div className="flex items-center justify-between">
              <span className="text-xs font-medium text-slate-500">{label}</span>
              <div className={`flex h-9 w-9 items-center justify-center rounded-xl ${color}`}>
                <Icon className="h-4.5 w-4.5" />
              </div>
            </div>
            <div className="mt-3 flex items-baseline gap-1.5">
              <span className="text-2xl font-bold text-slate-900">{value}</span>
              <span className="text-xs font-medium text-slate-500">{unit}</span>
            </div>
          </div>
        ))}
      </div>

      {/* Charts + Recent History */}
      <div className="grid gap-6 lg:grid-cols-12">
        <div className="card p-6 lg:col-span-7">
          <div className="mb-4 flex items-center justify-between">
            <div>
              <h2 className="text-base font-semibold text-slate-900">Weekly Calorie Consumption</h2>
              <p className="text-xs text-slate-500">Last 7 days recorded meal intake (kcal)</p>
            </div>
            <Link to="/insights" className="text-xs font-semibold text-brand-700 hover:text-brand-800">
              Full Insights &rarr;
            </Link>
          </div>
          <WeeklyCalorieChart data={weekly?.daily_trends || []} />
        </div>

        <div className="card p-6 lg:col-span-5">
          <div className="mb-4 flex items-center justify-between">
            <div>
              <h2 className="text-base font-semibold text-slate-900">Recent Meal Analyses</h2>
              <p className="text-xs text-slate-500">Your latest saved food recognitions</p>
            </div>
            <Link to="/history" className="text-xs font-semibold text-brand-700 hover:text-brand-800">
              View All &rarr;
            </Link>
          </div>

          {recentMeals.length === 0 ? (
            <div className="flex h-52 flex-col items-center justify-center rounded-xl border border-dashed border-emerald-200 bg-brand-50/40 p-6 text-center">
              <Camera className="mb-2 h-8 w-8 text-brand-600" />
              <p className="text-sm font-medium text-slate-700">No meals analyzed yet</p>
              <p className="mt-1 text-xs text-slate-500">
                Upload a meal photo to detect multiple food items and calculate nutrition.
              </p>
              <Link to="/analyze" className="btn-primary mt-4 text-xs">
                Analyze Your First Meal
              </Link>
            </div>
          ) : (
            <div className="space-y-3">
              {recentMeals.slice(0, 4).map((meal) => (
                <Link
                  key={meal.id}
                  to={`/history/${meal.id}`}
                  className="flex items-center gap-3.5 rounded-xl border border-slate-100 p-2.5 transition hover:border-brand-200 hover:bg-brand-50/40"
                >
                  {meal.annotated_image_path || meal.image_path ? (
                    <img
                      src={meal.annotated_image_path || meal.image_path}
                      alt={meal.meal_name}
                      className="h-14 w-14 shrink-0 rounded-xl object-cover"
                    />
                  ) : (
                    <div className="flex h-14 w-14 shrink-0 items-center justify-center rounded-xl bg-brand-50 text-brand-700">
                      <Utensils className="h-5 w-5" />
                    </div>
                  )}
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-sm font-semibold text-slate-900">{meal.meal_name}</p>
                    <div className="mt-0.5 flex items-center gap-2 text-xs text-slate-500">
                      <span>{meal.meal_type}</span>
                      <span>&bull;</span>
                      <span>{meal.item_count} item(s)</span>
                    </div>
                  </div>
                  <div className="text-right">
                    <p className="text-sm font-bold text-brand-700">{meal.totals?.calories} kcal</p>
                    <p className="flex items-center justify-end gap-1 text-[11px] text-slate-400">
                      <Clock className="h-3 w-3" />
                      {new Date(meal.analyzed_at).toLocaleDateString()}
                    </p>
                  </div>
                </Link>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Quick Action Banner */}
      <div className="card flex flex-col items-start justify-between gap-4 bg-gradient-to-r from-brand-600 to-emerald-600 p-6 text-white sm:flex-row sm:items-center">
        <div>
          <h3 className="text-lg font-bold">Analyze a Multi-Item Meal Photo</h3>
          <p className="mt-1 text-sm text-emerald-50">
            Upload a plate with rice, curry, egg, salad, chapati, or any combination — NutriVision detects and estimates each item separately.
          </p>
        </div>
        <Link
          to="/analyze"
          className="inline-flex shrink-0 items-center gap-2 rounded-xl bg-white px-5 py-2.5 text-sm font-semibold text-brand-700 shadow-sm transition hover:bg-brand-50"
        >
          <span>Start Analysis</span>
          <ArrowRight className="h-4 w-4" />
        </Link>
      </div>
    </div>
  );
}
