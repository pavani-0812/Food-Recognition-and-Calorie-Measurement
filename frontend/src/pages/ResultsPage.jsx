import { Link, useLocation, useNavigate } from 'react-router-dom';
import { Camera } from 'lucide-react';
import FoodAnalysisResultsView from '../components/FoodAnalysisResultsView';

export default function ResultsPage() {
  const location = useLocation();
  const navigate = useNavigate();

  const stored = (() => {
    try {
      const raw = sessionStorage.getItem('nutrivision_latest_analysis');
      return raw ? JSON.parse(raw) : null;
    } catch {
      return null;
    }
  })();

  const analysis = location.state?.analysis || stored;

  if (!analysis) {
    return (
      <div className="card mx-auto max-w-xl p-10 text-center">
        <Camera className="mx-auto mb-3 h-10 w-10 text-brand-600" />
        <h2 className="text-lg font-bold text-slate-900">No Active Analysis</h2>
        <p className="mt-1 text-sm text-slate-500">
          Upload meal image(s) first to view individual food items and nutritional calculations.
        </p>
        <Link to="/analyze" className="btn-primary mt-5">
          Analyze a Meal
        </Link>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900">Food Analysis Results</h1>
        <p className="mt-1 text-sm text-slate-500">
          Review recognized food items across your uploaded images, refine portions or servings, and update your saved meal history.
        </p>
      </div>

      <FoodAnalysisResultsView
        initialAnalysis={analysis}
        mode="new"
        onSaved={(savedMeal) => {
          sessionStorage.setItem('nutrivision_latest_analysis', JSON.stringify(savedMeal));
        }}
        onAnalyzeAnother={() => navigate('/analyze')}
      />
    </div>
  );
}
