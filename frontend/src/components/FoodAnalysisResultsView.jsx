import { useEffect, useState } from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  Edit3,
  Plus,
  Save,
  Trash2,
  Eye,
  Info,
  Sparkles,
  Scale,
  Layers,
  Images,
  FileText,
} from 'lucide-react';
import { api } from '../services/api';
import { FoodContributionChart, MacronutrientPieChart } from './NutritionCharts';

export default function FoodAnalysisResultsView({
  initialAnalysis,
  mode = 'new', // 'new' | 'history'
  onSaved,
  onAnalyzeAnother,
}) {
  const [mealId, setMealId] = useState(initialAnalysis?.id || null);
  const [mealName, setMealName] = useState(
    initialAnalysis?.meal_name ||
      (initialAnalysis?.items?.length
        ? initialAnalysis.items
            .slice(0, 3)
            .map((i) => i.food_name)
            .join(', ')
        : 'Analyzed Meal')
  );
  const [mealType, setMealType] = useState(
    initialAnalysis?.meal_type === 'Snack' ? 'Snacks' : initialAnalysis?.meal_type || 'Lunch'
  );
  const [dietaryPreference, setDietaryPreference] = useState(
    initialAnalysis?.dietary_preference || 'Other'
  );
  const [mealServings, setMealServings] = useState(initialAnalysis?.servings ?? 1);
  const [description, setDescription] = useState(initialAnalysis?.description || '');

  const [items, setItems] = useState(initialAnalysis?.items || []);
  const [totals, setTotals] = useState(
    initialAnalysis?.totals || {
      calories: 0,
      protein: 0,
      carbs: 0,
      fat: 0,
      fiber: 0,
      sugar: 0,
    }
  );

  const imagesList =
    Array.isArray(initialAnalysis?.images) && initialAnalysis.images.length > 0
      ? initialAnalysis.images
      : initialAnalysis?.image_path
        ? [
            {
              image_index: 0,
              filename: initialAnalysis.image_path.split('/').pop(),
              image_path: initialAnalysis.image_path,
              annotated_image_path: initialAnalysis.annotated_image_path,
              image_width: initialAnalysis.image_width,
              image_height: initialAnalysis.image_height,
            },
          ]
        : [];

  const [activeImageIdx, setActiveImageIdx] = useState(0);
  const activeImage = imagesList[activeImageIdx] || imagesList[0] || null;
  const [showAnnotated, setShowAnnotated] = useState(
    Boolean(activeImage?.annotated_image_path || initialAnalysis?.annotated_image_path)
  );
  const [hoveredIdx, setHoveredIdx] = useState(null);

  // Editing item state
  const [editingIndex, setEditingIndex] = useState(null);
  const [editFoodQuery, setEditFoodQuery] = useState('');
  const [editSuggestions, setEditSuggestions] = useState([]);

  // Add missing item state
  const [addQuery, setAddQuery] = useState('');
  const [addGrams, setAddGrams] = useState(100);
  const [addServings, setAddServings] = useState(1);
  const [addSuggestions, setAddSuggestions] = useState([]);
  const [recalculating, setRecalculating] = useState(false);

  // Save status
  const [saving, setSaving] = useState(false);
  const [saveSuccess, setSaveSuccess] = useState(
    initialAnalysis?.saved && initialAnalysis?.id
      ? `Meal analysis automatically saved to your history (#${initialAnalysis.id}).`
      : ''
  );
  const [error, setError] = useState('');

  useEffect(() => {
    if (!editFoodQuery.trim()) {
      setEditSuggestions([]);
      return;
    }
    const timer = setTimeout(() => {
      api
        .searchFoods(editFoodQuery, 8)
        .then((res) => setEditSuggestions(res.foods || []))
        .catch(() => {});
    }, 180);
    return () => clearTimeout(timer);
  }, [editFoodQuery]);

  useEffect(() => {
    if (!addQuery.trim()) {
      setAddSuggestions([]);
      return;
    }
    const timer = setTimeout(() => {
      api
        .searchFoods(addQuery, 8)
        .then((res) => setAddSuggestions(res.foods || []))
        .catch(() => {});
    }, 180);
    return () => clearTimeout(timer);
  }, [addQuery]);

  const recalculateFromServer = async (nextItems) => {
    setRecalculating(true);
    setError('');
    try {
      const res = await api.recalculateMeal(nextItems);
      setItems(res.items || []);
      setTotals(res.totals);
    } catch (err) {
      setError(err.message || 'Failed to recalculate nutrition.');
    } finally {
      setRecalculating(false);
    }
  };

  const handleItemPortionChange = (idx, field, rawValue) => {
    const val = field === 'servings' ? Math.max(0.1, Number(rawValue) || 0.1) : Math.max(1, Number(rawValue) || 1);
    const updated = items.map((item, i) => (i === idx ? { ...item, [field]: val } : item));
    setItems(updated);
    recalculateFromServer(updated);
  };

  const handleFoodNameApply = (idx, chosenName) => {
    if (!chosenName.trim()) return;
    const updated = items.map((item, i) =>
      i === idx
        ? {
            ...item,
            food_name: chosenName.trim(),
            is_corrected: true,
            low_confidence: false,
          }
        : item
    );
    setEditingIndex(null);
    setEditFoodQuery('');
    recalculateFromServer(updated);
  };

  const handleRemoveItem = (idx) => {
    const updated = items.filter((_, i) => i !== idx);
    recalculateFromServer(updated);
  };

  const handleAddMissingFood = async (chosenName, defaultGrams) => {
    const name = (chosenName || addQuery).trim();
    if (!name) return;
    const grams = Math.max(1, Number(defaultGrams || addGrams) || 100);
    const srv = Math.max(0.1, Number(addServings) || 1);
    const nextItems = [
      ...items,
      {
        food_name: name,
        portion_grams: grams,
        servings: srv,
        source_image_index: activeImageIdx,
        source_image_name: activeImage?.filename || 'Manual Entry',
        is_manual: true,
        is_corrected: false,
        confidence: 1.0,
        low_confidence: false,
      },
    ];
    setAddQuery('');
    setAddSuggestions([]);
    await recalculateFromServer(nextItems);
  };

  const handleSave = async () => {
    if (items.length === 0) {
      setError('Add at least one food item before saving this meal.');
      return;
    }
    setSaving(true);
    setError('');
    setSaveSuccess('');
    try {
      const payload = {
        meal_name: mealName.trim() || 'Analyzed Meal',
        meal_type: mealType,
        dietary_preference: dietaryPreference,
        servings: Math.max(0.1, Number(mealServings) || 1),
        description: description.trim() || null,
        image_path: initialAnalysis.image_path || activeImage?.image_path,
        annotated_image_path: initialAnalysis.annotated_image_path || activeImage?.annotated_image_path,
        image_width: initialAnalysis.image_width || activeImage?.image_width,
        image_height: initialAnalysis.image_height || activeImage?.image_height,
        images: imagesList,
        items,
      };
      const res = mealId ? await api.updateMeal(mealId, payload) : await api.saveMeal(payload);
      if (res.meal?.id) setMealId(res.meal.id);
      setSaveSuccess(res.message || 'Meal analysis saved to history!');
      if (onSaved) onSaved(res.meal);
    } catch (err) {
      setError(err.message || 'Could not save meal analysis.');
    } finally {
      setSaving(false);
    }
  };

  const activeImageSrc =
    showAnnotated && activeImage?.annotated_image_path
      ? activeImage.annotated_image_path
      : activeImage?.image_path;

  const imgW = activeImage?.image_width || 1;
  const imgH = activeImage?.image_height || 1;

  return (
    <div className="space-y-6">
      {/* Low/No Detection Banner */}
      {initialAnalysis?.status === 'no_food_detected' && items.length === 0 && (
        <div className="flex items-start gap-3 rounded-2xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">
          <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-amber-600" />
          <div>
            <p className="font-semibold">No food regions automatically detected</p>
            <p className="mt-0.5 text-xs text-amber-800">
              {initialAnalysis.message} You can add the food items in your meal manually below and save.
            </p>
          </div>
        </div>
      )}

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
          {error}
        </div>
      )}
      {saveSuccess && (
        <div className="flex items-center gap-2 rounded-xl border border-brand-200 bg-brand-50 px-4 py-3 text-sm font-medium text-brand-800">
          <CheckCircle2 className="h-4.5 w-4.5 text-brand-600" />
          <span>{saveSuccess}</span>
        </div>
      )}

      {/* Top Controls & Save Bar */}
      <div className="card space-y-4 p-5">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
          <div className="grid flex-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <div className="sm:col-span-2">
              <label className="mb-1 block text-xs font-semibold uppercase tracking-wide text-slate-500">
                Meal Title
              </label>
              <input
                type="text"
                value={mealName}
                onChange={(e) => setMealName(e.target.value)}
                className="input-field"
                placeholder="e.g., Chicken Curry & Rice Lunch"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold uppercase tracking-wide text-slate-500">
                Meal Type
              </label>
              <select
                value={mealType}
                onChange={(e) => setMealType(e.target.value)}
                className="input-field"
              >
                <option value="Breakfast">Breakfast</option>
                <option value="Lunch">Lunch</option>
                <option value="Dinner">Dinner</option>
                <option value="Snacks">Snacks</option>
              </select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold uppercase tracking-wide text-slate-500">
                Dietary Preference
              </label>
              <select
                value={dietaryPreference}
                onChange={(e) => setDietaryPreference(e.target.value)}
                className="input-field"
              >
                <option value="Vegetarian">Vegetarian</option>
                <option value="Non-Vegetarian">Non-Vegetarian</option>
                <option value="Vegan">Vegan</option>
                <option value="Other">Other</option>
              </select>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            {onAnalyzeAnother && (
              <button type="button" onClick={onAnalyzeAnother} className="btn-secondary">
                <Sparkles className="h-4 w-4" />
                <span>Analyze Another Meal</span>
              </button>
            )}
            <button type="button" onClick={handleSave} disabled={saving} className="btn-primary">
              <Save className="h-4 w-4" />
              <span>
                {saving
                  ? 'Saving...'
                  : mealId
                    ? mode === 'history'
                      ? 'Update Saved Analysis'
                      : 'Save Changes to History'
                    : 'Save Analysis'}
              </span>
            </button>
          </div>
        </div>

        <div className="grid gap-3 border-t border-slate-100 pt-3 sm:grid-cols-4">
          <div>
            <label className="mb-1 block text-xs font-semibold uppercase tracking-wide text-slate-500">
              Meal Servings
            </label>
            <input
              type="number"
              min={0.1}
              max={50}
              step={0.5}
              value={mealServings}
              onChange={(e) => setMealServings(e.target.value)}
              className="input-field"
            />
          </div>
          <div className="sm:col-span-3">
            <label className="mb-1 block text-xs font-semibold uppercase tracking-wide text-slate-500">
              Food Description
            </label>
            <input
              type="text"
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Optional description of ingredients or preparation..."
              className="input-field"
            />
          </div>
        </div>
      </div>

      {/* Section A + Section D: Image(s) with Bounding Boxes + Meal Summary */}
      <div className="grid gap-6 lg:grid-cols-12">
        {/* A. Uploaded Meal Image(s) with Bounding Boxes */}
        <div className="card p-5 lg:col-span-6">
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-base font-semibold text-slate-900">
                Detected Food Regions {imagesList.length > 1 ? `(${imagesList.length} Images)` : ''}
              </h2>
              <p className="text-xs text-slate-500">
                {items.length} food item(s) detected &bull; Hover items to highlight
              </p>
            </div>
            {activeImage?.annotated_image_path && (
              <button
                type="button"
                onClick={() => setShowAnnotated(!showAnnotated)}
                className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
              >
                <Eye className="h-3.5 w-3.5" />
                <span>{showAnnotated ? 'Show Original' : 'Show Annotated'}</span>
              </button>
            )}
          </div>

          {/* Multi-image selector tabs */}
          {imagesList.length > 1 && (
            <div className="mb-3 flex flex-wrap gap-2">
              {imagesList.map((img, idx) => (
                <button
                  key={img.image_path || idx}
                  type="button"
                  onClick={() => setActiveImageIdx(idx)}
                  className={`inline-flex items-center gap-1.5 rounded-xl px-3 py-1.5 text-xs font-semibold transition ${
                    activeImageIdx === idx
                      ? 'bg-brand-600 text-white shadow-sm'
                      : 'border border-slate-200 bg-white text-slate-600 hover:bg-brand-50'
                  }`}
                >
                  <Images className="h-3.5 w-3.5" />
                  <span>
                    Image {idx + 1}
                    {img.filename ? `: ${img.filename.slice(0, 14)}` : ''}
                  </span>
                </button>
              ))}
            </div>
          )}

          <div className="relative overflow-hidden rounded-xl border border-slate-200 bg-slate-900/5">
            {activeImageSrc ? (
              <div className="relative">
                <img
                  src={activeImageSrc}
                  alt="Meal food detections"
                  className="max-h-[420px] w-full object-contain"
                />
                {!showAnnotated &&
                  hoveredIdx !== null &&
                  items[hoveredIdx]?.bbox &&
                  (items[hoveredIdx]?.source_image_index ?? 0) === activeImageIdx && (
                    <svg
                      viewBox={`0 0 ${imgW} ${imgH}`}
                      className="pointer-events-none absolute inset-0 h-full w-full"
                      preserveAspectRatio="xMidYMid meet"
                    >
                      {(() => {
                        const [x1, y1, x2, y2] = items[hoveredIdx].bbox;
                        return (
                          <rect
                            x={x1}
                            y={y1}
                            width={x2 - x1}
                            height={y2 - y1}
                            fill="rgba(22, 163, 74, 0.16)"
                            stroke="#16a34a"
                            strokeWidth={4}
                          />
                        );
                      })()}
                    </svg>
                  )}
              </div>
            ) : (
              <div className="flex h-64 flex-col items-center justify-center bg-brand-50/40 p-6 text-center">
                <FileText className="mb-2 h-8 w-8 text-brand-600" />
                <p className="text-sm font-semibold text-slate-800">Text-Based Meal Analysis</p>
                <p className="mt-1 max-w-sm text-xs text-slate-500">
                  {initialAnalysis?.food_text ||
                    description ||
                    'Nutrition calculated from your text food entries.'}
                </p>
              </div>
            )}
          </div>
        </div>

        {/* D. Total Meal Nutritional Summary */}
        <div className="card flex flex-col justify-between p-5 lg:col-span-6">
          <div>
            <div className="mb-4 flex items-center justify-between">
              <div>
                <h2 className="text-base font-semibold text-slate-900">Total Meal Nutrition</h2>
                <p className="text-xs text-slate-500">
                  Combined across {items.length} item(s) &bull; {mealType} &bull; {dietaryPreference}
                </p>
              </div>
              {recalculating && (
                <span className="rounded-full bg-brand-50 px-2.5 py-1 text-xs font-medium text-brand-700">
                  Recalculating...
                </span>
              )}
            </div>

            <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
              {[
                { label: 'Total Calories', val: totals.calories, unit: 'kcal', accent: 'bg-brand-50 text-brand-800 border-brand-200' },
                { label: 'Protein', val: totals.protein, unit: 'g', accent: 'bg-emerald-50 text-emerald-800 border-emerald-200' },
                { label: 'Carbohydrates', val: totals.carbs, unit: 'g', accent: 'bg-sky-50 text-sky-800 border-sky-200' },
                { label: 'Total Fat', val: totals.fat, unit: 'g', accent: 'bg-amber-50 text-amber-800 border-amber-200' },
                { label: 'Dietary Fiber', val: totals.fiber, unit: 'g', accent: 'bg-teal-50 text-teal-800 border-teal-200' },
                { label: 'Sugar', val: totals.sugar, unit: 'g', accent: 'bg-rose-50 text-rose-800 border-rose-200' },
              ].map((stat) => (
                <div key={stat.label} className={`rounded-xl border p-3.5 ${stat.accent}`}>
                  <p className="text-[11px] font-semibold uppercase tracking-wide opacity-80">
                    {stat.label}
                  </p>
                  <p className="mt-1.5 text-xl font-bold">
                    {stat.val} <span className="text-xs font-medium">{stat.unit}</span>
                  </p>
                </div>
              ))}
            </div>

            {description && (
              <div className="mt-4 rounded-xl border border-emerald-100 bg-brand-50/40 px-3.5 py-2.5 text-xs text-slate-700">
                <span className="font-semibold text-slate-800">Meal Note:</span> {description}
              </div>
            )}
          </div>

          <div className="mt-4 flex items-start gap-2 rounded-xl bg-slate-50 p-3 text-xs text-slate-600">
            <Info className="mt-0.5 h-4 w-4 shrink-0 text-slate-400" />
            <span>
              Nutritional estimates are scaled from per-100g USDA FoodData Central or reference
              compositions using (portion grams &times; servings). Informational estimates only, not medical advice.
            </span>
          </div>
        </div>
      </div>

      {/* Section B, C, F, G: Individual Food Analysis Cards + Add Missing Food */}
      <div className="card p-5 sm:p-6">
        <div className="mb-5 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h2 className="text-base font-semibold text-slate-900">
              Individual Food Items, Portions &amp; Servings
            </h2>
            <p className="text-xs text-slate-500">
              Adjust portion grams, servings, or food names — item and total meal calories recalculate immediately.
            </p>
          </div>
        </div>

        <div className="space-y-4">
          {items.map((item, idx) => {
            const confPct = Math.round((item.confidence || 0) * 100);
            const itemServings = item.servings ?? 1;
            const totalGrams = (Number(item.portion_grams || 0) * Number(itemServings)).toFixed(1);
            return (
              <div
                key={`${item.food_name}-${idx}`}
                onMouseEnter={() => {
                  setHoveredIdx(idx);
                  if (item.source_image_index !== undefined && item.source_image_index < imagesList.length) {
                    setActiveImageIdx(item.source_image_index);
                  }
                }}
                onMouseLeave={() => setHoveredIdx(null)}
                className="rounded-2xl border border-slate-200/90 bg-white p-4 transition hover:border-brand-300"
              >
                <div className="flex flex-col gap-4 md:flex-row md:items-start">
                  {item.crop_image_path ? (
                    <img
                      src={item.crop_image_path}
                      alt={item.food_name}
                      className="h-24 w-24 shrink-0 rounded-xl border border-slate-100 object-cover"
                    />
                  ) : (
                    <div className="flex h-24 w-24 shrink-0 flex-col items-center justify-center rounded-xl bg-brand-50 text-xs font-semibold text-brand-700">
                      <FileText className="mb-1 h-4 w-4" />
                      <span>{item.detector_label === 'Text Input' ? 'Text' : 'Manual'}</span>
                    </div>
                  )}

                  <div className="flex-1 space-y-3">
                    <div className="flex flex-wrap items-start justify-between gap-2">
                      <div>
                        <div className="flex flex-wrap items-center gap-2">
                          <h3 className="text-base font-bold text-slate-900">{item.food_name}</h3>
                          {imagesList.length > 1 && (
                            <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-[11px] font-semibold text-slate-700">
                              Image {(item.source_image_index ?? 0) + 1}
                            </span>
                          )}
                          {item.is_manual ? (
                            <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-[11px] font-semibold text-slate-700">
                              Added Manually
                            </span>
                          ) : (
                            <span
                              className={`rounded-full px-2.5 py-0.5 text-[11px] font-semibold ${
                                item.low_confidence
                                  ? 'bg-amber-100 text-amber-800'
                                  : 'bg-brand-100 text-brand-800'
                              }`}
                            >
                              {confPct}% confidence
                            </span>
                          )}
                          {item.is_corrected && (
                            <span className="rounded-full bg-sky-100 px-2.5 py-0.5 text-[11px] font-semibold text-sky-800">
                              User Corrected
                            </span>
                          )}
                          <span
                            className={`rounded-full px-2.5 py-0.5 text-[11px] font-medium ${
                              item.is_verified_nutrition
                                ? 'bg-emerald-50 text-emerald-700 ring-1 ring-emerald-200'
                                : 'bg-amber-50 text-amber-700 ring-1 ring-amber-200'
                            }`}
                          >
                            {item.is_verified_nutrition ? 'Verified USDA Data' : 'Estimated Reference'}
                          </span>
                        </div>

                        {!item.is_manual && (item.detector_label || item.classifier_label) && (
                          <p className="mt-1 text-xs text-slate-500">
                            Detector: <span className="font-medium">{item.detector_label || 'N/A'}</span>
                            {' '}&bull; MobileNetV2:{' '}
                            <span className="font-medium">{item.classifier_label || 'N/A'}</span>
                            {item.source_image_name ? ` • Source: ${item.source_image_name}` : ''}
                          </p>
                        )}
                      </div>

                      <div className="flex items-center gap-2">
                        <button
                          type="button"
                          onClick={() => {
                            if (editingIndex === idx) {
                              setEditingIndex(null);
                            } else {
                              setEditingIndex(idx);
                              setEditFoodQuery(item.food_name);
                            }
                          }}
                          className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                        >
                          <Edit3 className="h-3.5 w-3.5" />
                          <span>Correct Food</span>
                        </button>
                        <button
                          type="button"
                          onClick={() => handleRemoveItem(idx)}
                          className="inline-flex items-center gap-1 rounded-lg border border-rose-200 px-2.5 py-1.5 text-xs font-medium text-rose-600 hover:bg-rose-50"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                          <span>Remove</span>
                        </button>
                      </div>
                    </div>

                    {item.low_confidence && (
                      <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-amber-200 bg-amber-50/80 px-3 py-2 text-xs text-amber-900">
                        <div className="flex items-center gap-2">
                          <AlertTriangle className="h-4 w-4 shrink-0 text-amber-600" />
                          <span>
                            Low recognition confidence ({confPct}%). Verify or choose an alternative:
                          </span>
                        </div>
                        {Array.isArray(item.top_predictions) && item.top_predictions.length > 0 && (
                          <div className="flex flex-wrap gap-1.5">
                            {item.top_predictions.map((cand) => (
                              <button
                                key={cand.raw_class}
                                type="button"
                                onClick={() => handleFoodNameApply(idx, cand.label)}
                                className="rounded-lg bg-white px-2 py-1 text-[11px] font-semibold text-amber-900 shadow-sm ring-1 ring-amber-200 hover:bg-brand-50"
                              >
                                {cand.label} ({Math.round(cand.probability * 100)}%)
                              </button>
                            ))}
                          </div>
                        )}
                      </div>
                    )}

                    {editingIndex === idx && (
                      <div className="rounded-xl border border-brand-200 bg-brand-50/40 p-3">
                        <div className="flex flex-wrap gap-2">
                          <input
                            type="text"
                            value={editFoodQuery}
                            onChange={(e) => setEditFoodQuery(e.target.value)}
                            placeholder="Search or enter food name..."
                            className="input-field flex-1 bg-white"
                          />
                          <button
                            type="button"
                            onClick={() => handleFoodNameApply(idx, editFoodQuery)}
                            className="btn-primary text-xs"
                          >
                            Apply Name
                          </button>
                        </div>
                        {editSuggestions.length > 0 && (
                          <div className="mt-2 flex flex-wrap gap-1.5">
                            {editSuggestions.map((s) => (
                              <button
                                key={s.key}
                                type="button"
                                onClick={() => handleFoodNameApply(idx, s.display_name)}
                                className="rounded-lg bg-white px-2.5 py-1 text-xs font-medium text-slate-700 ring-1 ring-slate-200 hover:bg-brand-50 hover:text-brand-800"
                              >
                                {s.display_name}
                              </button>
                            ))}
                          </div>
                        )}
                      </div>
                    )}

                    {/* Portion Size + Servings + Nutrients Grid */}
                    <div className="grid gap-3 pt-1 sm:grid-cols-8">
                      <div className="sm:col-span-2">
                        <label className="mb-1 flex items-center gap-1 text-[11px] font-semibold uppercase text-slate-500">
                          <Scale className="h-3 w-3" />
                          <span>Portion (g)</span>
                        </label>
                        <input
                          type="number"
                          min={1}
                          max={5000}
                          step={5}
                          value={item.portion_grams}
                          onChange={(e) => handleItemPortionChange(idx, 'portion_grams', e.target.value)}
                          className="input-field py-1.5 text-sm font-semibold"
                        />
                      </div>
                      <div>
                        <label className="mb-1 flex items-center gap-1 text-[11px] font-semibold uppercase text-slate-500">
                          <Layers className="h-3 w-3" />
                          <span>Servings</span>
                        </label>
                        <input
                          type="number"
                          min={0.1}
                          max={50}
                          step={0.5}
                          value={itemServings}
                          onChange={(e) => handleItemPortionChange(idx, 'servings', e.target.value)}
                          className="input-field py-1.5 text-sm font-semibold"
                        />
                      </div>
                      {[
                        ['Calories', `${item.nutrition?.calories ?? 0} kcal`],
                        ['Protein', `${item.nutrition?.protein ?? 0} g`],
                        ['Carbs', `${item.nutrition?.carbs ?? 0} g`],
                        ['Fat', `${item.nutrition?.fat ?? 0} g`],
                        ['Fiber / Sugar', `${item.nutrition?.fiber ?? 0}g / ${item.nutrition?.sugar ?? 0}g`],
                      ].map(([lbl, val]) => (
                        <div key={lbl} className="rounded-xl bg-slate-50 px-3 py-2">
                          <p className="text-[11px] font-medium text-slate-500">{lbl}</p>
                          <p className="mt-0.5 text-sm font-bold text-slate-800">{val}</p>
                        </div>
                      ))}
                    </div>

                    <p className="text-[11px] text-slate-400">
                      Total portion: {totalGrams} g &bull; Source: {item.nutrition_source} &bull; {item.portion_method}
                    </p>
                  </div>
                </div>
              </div>
            );
          })}
        </div>

        {/* Add Missing Food Item Manually */}
        <div className="mt-6 rounded-2xl border border-dashed border-emerald-300 bg-brand-50/40 p-4">
          <h3 className="text-sm font-semibold text-slate-900">Add Missing Food Item</h3>
          <p className="mt-0.5 text-xs text-slate-500">
            Did the detector miss a side dish or beverage? Search the nutrition database and add it manually.
          </p>
          <div className="mt-3 flex flex-col gap-2 sm:flex-row">
            <input
              type="text"
              value={addQuery}
              onChange={(e) => setAddQuery(e.target.value)}
              placeholder="e.g., Boiled Egg, Chapati, Dal, Steamed Rice..."
              className="input-field flex-1 bg-white"
            />
            <input
              type="number"
              min={1}
              max={3000}
              value={addGrams}
              onChange={(e) => setAddGrams(e.target.value)}
              className="input-field w-full bg-white sm:w-28"
              placeholder="Grams"
              title="Portion size (grams)"
            />
            <input
              type="number"
              min={0.1}
              max={50}
              step={0.5}
              value={addServings}
              onChange={(e) => setAddServings(e.target.value)}
              className="input-field w-full bg-white sm:w-24"
              placeholder="Servings"
              title="Number of servings"
            />
            <button
              type="button"
              onClick={() => handleAddMissingFood()}
              className="btn-primary shrink-0"
            >
              <Plus className="h-4 w-4" />
              <span>Add Food</span>
            </button>
          </div>
          {addSuggestions.length > 0 && (
            <div className="mt-2.5 flex flex-wrap gap-1.5">
              {addSuggestions.map((s) => (
                <button
                  key={s.key}
                  type="button"
                  onClick={() => handleAddMissingFood(s.display_name, s.typical_serving_g)}
                  className="rounded-lg bg-white px-2.5 py-1 text-xs font-medium text-slate-700 ring-1 ring-emerald-200 hover:bg-brand-100"
                >
                  + {s.display_name} ({s.typical_serving_g}g)
                </button>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Section E: Charts */}
      <div className="grid gap-6 lg:grid-cols-2">
        <div className="card p-6">
          <h2 className="text-base font-semibold text-slate-900">Macronutrient Distribution</h2>
          <p className="mb-2 text-xs text-slate-500">Protein, Carbohydrates, and Fat breakdown (grams)</p>
          <MacronutrientPieChart totals={totals} />
        </div>

        <div className="card p-6">
          <h2 className="text-base font-semibold text-slate-900">Individual Food Calorie Contribution</h2>
          <p className="mb-2 text-xs text-slate-500">Caloric contribution per detected or added food item</p>
          <FoodContributionChart items={items} />
        </div>
      </div>

      {/* Complete Meal Nutritional Breakdown Table */}
      <div className="card overflow-hidden">
        <div className="border-b border-slate-100 px-6 py-4">
          <h2 className="text-base font-semibold text-slate-900">Complete Meal Nutritional Breakdown</h2>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-50 text-xs font-semibold uppercase text-slate-500">
              <tr>
                <th className="px-6 py-3">Food Item</th>
                <th className="px-4 py-3">Portion</th>
                <th className="px-4 py-3">Servings</th>
                <th className="px-4 py-3">Calories</th>
                <th className="px-4 py-3">Protein</th>
                <th className="px-4 py-3">Carbs</th>
                <th className="px-4 py-3">Fat</th>
                <th className="px-4 py-3">Fiber</th>
                <th className="px-4 py-3">Sugar</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {items.map((it, idx) => (
                <tr key={idx} className="hover:bg-brand-50/30">
                  <td className="px-6 py-3 font-medium text-slate-900">{it.food_name}</td>
                  <td className="px-4 py-3 text-slate-600">{it.portion_grams} g</td>
                  <td className="px-4 py-3 text-slate-600">{it.servings ?? 1}x</td>
                  <td className="px-4 py-3 font-semibold text-slate-800">{it.nutrition?.calories} kcal</td>
                  <td className="px-4 py-3 text-slate-600">{it.nutrition?.protein} g</td>
                  <td className="px-4 py-3 text-slate-600">{it.nutrition?.carbs} g</td>
                  <td className="px-4 py-3 text-slate-600">{it.nutrition?.fat} g</td>
                  <td className="px-4 py-3 text-slate-600">{it.nutrition?.fiber} g</td>
                  <td className="px-4 py-3 text-slate-600">{it.nutrition?.sugar} g</td>
                </tr>
              ))}
              <tr className="bg-brand-50/70 font-bold text-slate-900">
                <td className="px-6 py-3">Total Meal Composition</td>
                <td className="px-4 py-3" colSpan={2}>
                  {items
                    .reduce(
                      (acc, it) => acc + Number(it.portion_grams || 0) * Number(it.servings || 1),
                      0
                    )
                    .toFixed(1)}{' '}
                  g total
                </td>
                <td className="px-4 py-3 text-brand-800">{totals.calories} kcal</td>
                <td className="px-4 py-3">{totals.protein} g</td>
                <td className="px-4 py-3">{totals.carbs} g</td>
                <td className="px-4 py-3">{totals.fat} g</td>
                <td className="px-4 py-3">{totals.fiber} g</td>
                <td className="px-4 py-3">{totals.sugar} g</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
