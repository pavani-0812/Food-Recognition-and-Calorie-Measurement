import { useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { ArrowLeft, Trash2 } from 'lucide-react';
import { api } from '../services/api';
import FoodAnalysisResultsView from '../components/FoodAnalysisResultsView';

export default function HistoryDetailPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const [meal, setMeal] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    api
      .getMealDetail(id)
      .then((res) => setMeal(res.meal))
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }, [id]);

  const handleDelete = async () => {
    if (!window.confirm('Delete this saved meal analysis?')) return;
    try {
      await api.deleteMeal(id);
      navigate('/history');
    } catch (err) {
      setError(err.message);
    }
  };

  if (loading) {
    return (
      <div className="flex h-64 items-center justify-center">
        <div className="h-8 w-8 animate-spin rounded-full border-4 border-brand-200 border-t-brand-600" />
      </div>
    );
  }

  if (error || !meal) {
    return (
      <div className="card p-8 text-center">
        <p className="text-sm text-rose-600">{error || 'Meal record not found.'}</p>
        <Link to="/history" className="btn-secondary mt-4">
          Back to History
        </Link>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <Link to="/history" className="btn-secondary px-3 py-2">
            <ArrowLeft className="h-4 w-4" />
          </Link>
          <div>
            <h1 className="text-2xl font-bold tracking-tight text-slate-900">{meal.meal_name}</h1>
            <p className="text-xs text-slate-500">
              Analyzed on {new Date(meal.analyzed_at).toLocaleString()} &bull; {meal.meal_type}
            </p>
          </div>
        </div>

        <button
          type="button"
          onClick={handleDelete}
          className="inline-flex items-center gap-1.5 rounded-xl border border-rose-200 bg-white px-3.5 py-2 text-xs font-semibold text-rose-600 hover:bg-rose-50"
        >
          <Trash2 className="h-4 w-4" />
          <span>Delete Record</span>
        </button>
      </div>

      <FoodAnalysisResultsView
        initialAnalysis={meal}
        mode="history"
        onSaved={(updated) => setMeal(updated)}
        onAnalyzeAnother={() => navigate('/analyze')}
      />
    </div>
  );
}
