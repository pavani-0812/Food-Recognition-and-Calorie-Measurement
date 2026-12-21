import { useEffect, useState } from 'react';
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  PieChart,
  Pie,
  Cell,
} from 'recharts';
import { Info, Save, Target } from 'lucide-react';
import { api } from '../services/api';
import { useAuth } from '../hooks/useAuth';

const MEAL_COLORS = ['#16a34a', '#0ea5e9', '#f59e0b', '#8b5cf6', '#ec4899'];

export default function InsightsPage() {
  const { refreshProfile } = useAuth();
  const [daily, setDaily] = useState(null);
  const [weekly, setWeekly] = useState(null);
  const [loading, setLoading] = useState(true);
  const [targets, setTargets] = useState({ calories: 2000, protein: 75, carbs: 250, fat: 65 });
  const [savingTargets, setSavingTargets] = useState(false);
  const [msg, setMsg] = useState('');
  const [err, setErr] = useState('');

  useEffect(() => {
    Promise.all([api.getDailyNutrition(), api.getWeeklyNutrition()])
      .then(([d, w]) => {
        setDaily(d);
        setWeekly(w);
        if (d?.targets) {
          setTargets({
            calories: d.targets.calories ?? 2000,
            protein: d.targets.protein ?? 75,
            carbs: d.targets.carbs ?? 250,
            fat: d.targets.fat ?? 65,
          });
        }
      })
      .catch((e) => setErr(e.message))
      .finally(() => setLoading(false));
  }, []);

  const handleSaveTargets = async (e) => {
    e.preventDefault();
    setSavingTargets(true);
    setMsg('');
    setErr('');
    try {
      await api.updateProfile({
        targets: {
          calories: targets.calories === '' ? null : Number(targets.calories),
          protein: targets.protein === '' ? null : Number(targets.protein),
          carbs: targets.carbs === '' ? null : Number(targets.carbs),
          fat: targets.fat === '' ? null : Number(targets.fat),
        },
      });
      await refreshProfile();
      setMsg('Daily nutrition reference targets updated.');
    } catch (error) {
      setErr(error.message);
    } finally {
      setSavingTargets(false);
    }
  };

  if (loading) {
    return (
      <div className="flex h-64 items-center justify-center">
        <div className="h-8 w-8 animate-spin rounded-full border-4 border-brand-200 border-t-brand-600" />
      </div>
    );
  }

  const todayTotals = daily?.totals || { calories: 0, protein: 0, carbs: 0, fat: 0 };
  const mealWise = weekly?.meal_wise_distribution || [];

  const progressRows = [
    { key: 'calories', label: 'Daily Calories', unit: 'kcal', val: todayTotals.calories, target: Number(targets.calories) || 0, bar: 'bg-brand-600' },
    { key: 'protein', label: 'Daily Protein', unit: 'g', val: todayTotals.protein, target: Number(targets.protein) || 0, bar: 'bg-emerald-500' },
    { key: 'carbs', label: 'Daily Carbohydrates', unit: 'g', val: todayTotals.carbs, target: Number(targets.carbs) || 0, bar: 'bg-sky-500' },
    { key: 'fat', label: 'Daily Fats', unit: 'g', val: todayTotals.fat, target: Number(targets.fat) || 0, bar: 'bg-amber-500' },
  ];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900">Nutrition Insights</h1>
        <p className="mt-1 text-sm text-slate-500">
          Daily intake summary, 7-day macronutrient trends, and meal-wise calorie breakdown.
        </p>
      </div>

      {/* Informational Disclaimer */}
      <div className="flex items-start gap-2.5 rounded-2xl border border-emerald-200 bg-brand-50/70 px-4 py-3 text-xs text-slate-700">
        <Info className="mt-0.5 h-4 w-4 shrink-0 text-brand-700" />
        <span>
          NutriVision provides automated nutritional estimates for informational meal tracking only.
          Values are not medical advice and do not prescribe diets or clinical nutrition plans.
        </span>
      </div>

      {/* Daily Progress vs Optional Targets */}
      <div className="grid gap-6 lg:grid-cols-12">
        <div className="card p-6 lg:col-span-7">
          <h2 className="text-base font-semibold text-slate-900">Today&apos;s Nutritional Intake</h2>
          <p className="mb-4 text-xs text-slate-500">
            Compared against your optional personal reference targets
          </p>
          <div className="space-y-4">
            {progressRows.map((row) => {
              const pct = row.target > 0 ? Math.min(100, Math.round((row.val / row.target) * 100)) : 0;
              return (
                <div key={row.key}>
                  <div className="mb-1 flex items-center justify-between text-sm">
                    <span className="font-medium text-slate-700">{row.label}</span>
                    <span className="font-semibold text-slate-900">
                      {row.val} {row.unit}
                      {row.target > 0 ? ` / ${row.target} ${row.unit} (${pct}%)` : ''}
                    </span>
                  </div>
                  <div className="h-2.5 w-full overflow-hidden rounded-full bg-slate-100">
                    <div
                      className={`h-full rounded-full transition-all ${row.bar}`}
                      style={{ width: `${pct}%` }}
                    />
                  </div>
                </div>
              );
            })}
          </div>
        </div>

        {/* Optional Target Editor */}
        <form onSubmit={handleSaveTargets} className="card p-6 lg:col-span-5">
          <div className="mb-4 flex items-center gap-2">
            <Target className="h-4.5 w-4.5 text-brand-700" />
            <h2 className="text-base font-semibold text-slate-900">Optional Daily Targets</h2>
          </div>

          {msg && <div className="mb-3 rounded-xl bg-brand-50 px-3 py-2 text-xs text-brand-800">{msg}</div>}
          {err && <div className="mb-3 rounded-xl bg-rose-50 px-3 py-2 text-xs text-rose-700">{err}</div>}

          <div className="grid grid-cols-2 gap-3">
            {[
              ['calories', 'Calories (kcal)'],
              ['protein', 'Protein (g)'],
              ['carbs', 'Carbs (g)'],
              ['fat', 'Fats (g)'],
            ].map(([key, label]) => (
              <div key={key}>
                <label className="mb-1 block text-xs font-medium text-slate-600">{label}</label>
                <input
                  type="number"
                  min={0}
                  value={targets[key]}
                  onChange={(e) => setTargets((prev) => ({ ...prev, [key]: e.target.value }))}
                  className="input-field"
                />
              </div>
            ))}
          </div>

          <button type="submit" disabled={savingTargets} className="btn-primary mt-4 w-full">
            <Save className="h-4 w-4" />
            <span>{savingTargets ? 'Saving...' : 'Save Reference Targets'}</span>
          </button>
        </form>
      </div>

      {/* Weekly Trends + Meal-wise Calorie Distribution */}
      <div className="grid gap-6 lg:grid-cols-12">
        <div className="card p-6 lg:col-span-7">
          <h2 className="text-base font-semibold text-slate-900">Weekly Macronutrient Trends</h2>
          <p className="mb-3 text-xs text-slate-500">Daily protein, carbs, and fat (grams) over the past 7 days</p>
          <div className="h-72 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={weekly?.daily_trends || []} margin={{ top: 10, right: 16, left: -10, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="label" tick={{ fontSize: 12, fill: '#64748b' }} />
                <YAxis tick={{ fontSize: 12, fill: '#64748b' }} />
                <Tooltip contentStyle={{ borderRadius: '12px', border: '1px solid #dcfce7' }} />
                <Legend />
                <Bar dataKey="protein" name="Protein (g)" fill="#16a34a" radius={[4, 4, 0, 0]} />
                <Bar dataKey="carbs" name="Carbs (g)" fill="#0ea5e9" radius={[4, 4, 0, 0]} />
                <Bar dataKey="fat" name="Fat (g)" fill="#f59e0b" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="card p-6 lg:col-span-5">
          <h2 className="text-base font-semibold text-slate-900">Meal-wise Calorie Distribution</h2>
          <p className="mb-3 text-xs text-slate-500">7-day calories grouped by Breakfast, Lunch, Dinner, and Snack</p>
          {mealWise.length === 0 ? (
            <div className="flex h-64 items-center justify-center text-sm text-slate-400">
              No meal records in the past 7 days.
            </div>
          ) : (
            <div className="h-72 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie
                    data={mealWise}
                    dataKey="calories"
                    nameKey="meal_type"
                    cx="50%"
                    cy="50%"
                    innerRadius={52}
                    outerRadius={86}
                    paddingAngle={4}
                  >
                    {mealWise.map((entry, idx) => (
                      <Cell key={entry.meal_type} fill={MEAL_COLORS[idx % MEAL_COLORS.length]} />
                    ))}
                  </Pie>
                  <Tooltip formatter={(val) => [`${val} kcal`, 'Calories']} />
                  <Legend />
                </PieChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
