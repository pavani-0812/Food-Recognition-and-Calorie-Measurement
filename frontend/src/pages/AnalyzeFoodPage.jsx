import { useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  UploadCloud,
  Camera,
  X,
  Sparkles,
  Image as ImageIcon,
  AlertCircle,
  Plus,
  Trash2,
  UtensilsCrossed,
  FileText,
} from 'lucide-react';
import { api } from '../services/api';

const ACCEPTED_MIME_TYPES = new Set(['image/jpeg', 'image/jpg', 'image/png']);
const ACCEPTED_EXTENSIONS = new Set(['jpg', 'jpeg', 'png']);

function isSupportedFoodImage(file) {
  if (!file) return false;
  const ext = file.name?.split('.').pop()?.toLowerCase() || '';
  return ACCEPTED_MIME_TYPES.has(file.type?.toLowerCase()) || ACCEPTED_EXTENSIONS.has(ext);
}

export default function AnalyzeFoodPage() {
  const navigate = useNavigate();
  const fileInputRef = useRef(null);
  const videoRef = useRef(null);
  const streamRef = useRef(null);

  const [selectedImages, setSelectedImages] = useState([]); // [{id, file, previewUrl}]
  const [dragActive, setDragActive] = useState(false);
  const [analyzing, setAnalyzing] = useState(false);
  const [error, setError] = useState('');

  // User meal & portion inputs
  const [foodText, setFoodText] = useState('');
  const [mealName, setMealName] = useState('');
  const [mealType, setMealType] = useState('Lunch');
  const [dietaryPreference, setDietaryPreference] = useState('Vegetarian');
  const [servings, setServings] = useState('1');
  const [portionGrams, setPortionGrams] = useState('');
  const [description, setDescription] = useState('');

  // Camera state
  const [cameraOpen, setCameraOpen] = useState(false);
  const [cameraError, setCameraError] = useState('');

  const selectedImagesRef = useRef(selectedImages);
  selectedImagesRef.current = selectedImages;

  useEffect(() => {
    return () => {
      selectedImagesRef.current.forEach((img) => URL.revokeObjectURL(img.previewUrl));
      stopCameraStream();
    };
  }, []);

  const stopCameraStream = () => {
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((t) => t.stop());
      streamRef.current = null;
    }
  };

  const addFiles = (fileList) => {
    const incoming = Array.from(fileList || []);
    if (incoming.length === 0) return;

    const rejected = [];
    const accepted = [];
    incoming.forEach((file) => {
      if (!isSupportedFoodImage(file)) {
        rejected.push(file.name);
      } else {
        accepted.push({
          id: `${file.name}-${file.size}-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
          file,
          previewUrl: URL.createObjectURL(file),
        });
      }
    });

    if (rejected.length > 0) {
      setError(`Unsupported file(s): ${rejected.join(', ')}. Please upload JPG, JPEG, or PNG images only.`);
    } else {
      setError('');
    }

    if (accepted.length > 0) {
      setSelectedImages((prev) => [...prev, ...accepted]);
    }
    if (fileInputRef.current) fileInputRef.current.value = '';
  };

  const handleDrop = (e) => {
    e.preventDefault();
    setDragActive(false);
    addFiles(e.dataTransfer?.files);
  };

  const removeImage = (id) => {
    setSelectedImages((prev) => {
      const target = prev.find((item) => item.id === id);
      if (target) URL.revokeObjectURL(target.previewUrl);
      return prev.filter((item) => item.id !== id);
    });
  };

  const clearAllImages = () => {
    selectedImages.forEach((img) => URL.revokeObjectURL(img.previewUrl));
    setSelectedImages([]);
    setError('');
    if (fileInputRef.current) fileInputRef.current.value = '';
  };

  const openCamera = async () => {
    setCameraError('');
    if (!navigator.mediaDevices?.getUserMedia) {
      setCameraError('Camera capture is not supported in this browser. Please upload an image instead.');
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: 'environment' },
      });
      streamRef.current = stream;
      setCameraOpen(true);
      setTimeout(() => {
        if (videoRef.current) {
          videoRef.current.srcObject = stream;
        }
      }, 50);
    } catch {
      setCameraError('Unable to access camera. Please check browser permissions or upload a photo.');
    }
  };

  const capturePhoto = () => {
    const video = videoRef.current;
    if (!video) return;
    const canvas = document.createElement('canvas');
    canvas.width = video.videoWidth || 1280;
    canvas.height = video.videoHeight || 720;
    const ctx = canvas.getContext('2d');
    ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
    canvas.toBlob(
      (blob) => {
        if (!blob) return;
        const file = new File([blob], `camera_meal_${Date.now()}.jpg`, { type: 'image/jpeg' });
        addFiles([file]);
        stopCameraStream();
        setCameraOpen(false);
      },
      'image/jpeg',
      0.92
    );
  };

  const handleAnalyze = async () => {
    if (selectedImages.length === 0 && !foodText.trim()) {
      setError('Please upload at least one meal image (JPG, JPEG, PNG) or enter food items in text format.');
      return;
    }

    const parsedServings = Number(servings);
    if (!Number.isFinite(parsedServings) || parsedServings <= 0 || parsedServings > 50) {
      setError('Number of servings must be between 0.1 and 50.');
      return;
    }

    if (portionGrams !== '') {
      const parsedPortion = Number(portionGrams);
      if (!Number.isFinite(parsedPortion) || parsedPortion <= 0 || parsedPortion > 5000) {
        setError('Portion size in grams must be between 1 and 5000 (or leave blank for AI estimation).');
        return;
      }
    }

    setError('');
    setAnalyzing(true);
    try {
      const files = selectedImages.map((item) => item.file);
      const result = await api.analyzeFood(files, {
        food_text: foodText.trim(),
        meal_name: mealName.trim(),
        meal_type: mealType,
        dietary_preference: dietaryPreference,
        servings: parsedServings,
        portion_grams: portionGrams !== '' ? Number(portionGrams) : '',
        description: description.trim(),
      });
      sessionStorage.setItem('nutrivision_latest_analysis', JSON.stringify(result));
      navigate('/results', { state: { analysis: result } });
    } catch (err) {
      setError(err.message || 'Food analysis failed. Please check your image or text input.');
    } finally {
      setAnalyzing(false);
    }
  };

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900">Analyze Meal (Image or Text)</h1>
        <p className="mt-1 text-sm text-slate-500">
          Upload one or multiple food images (JPG, JPEG, PNG), enter food items in text format, or combine both with your portion &amp; meal details.
        </p>
      </div>

      {error && (
        <div className="flex items-start gap-2.5 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
          <AlertCircle className="mt-0.5 h-4.5 w-4.5 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {cameraError && (
        <div className="flex items-start gap-2.5 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800">
          <AlertCircle className="mt-0.5 h-4.5 w-4.5 shrink-0" />
          <span>{cameraError}</span>
        </div>
      )}

      {/* Upload Dropzone & Multi-Image Preview Grid */}
      <div className="card p-6 sm:p-7">
        <div
          onDragOver={(e) => {
            e.preventDefault();
            setDragActive(true);
          }}
          onDragLeave={() => setDragActive(false)}
          onDrop={handleDrop}
          className={`flex flex-col items-center justify-center rounded-2xl border-2 border-dashed p-8 text-center transition ${
            dragActive
              ? 'border-brand-500 bg-brand-50/70'
              : 'border-emerald-200 bg-brand-50/30 hover:border-brand-400'
          }`}
        >
          <div className="mb-3 flex h-12 w-12 items-center justify-center rounded-2xl bg-brand-100 text-brand-700">
            <UploadCloud className="h-6 w-6" />
          </div>
          <h2 className="text-base font-semibold text-slate-900">
            Drag &amp; drop one or multiple meal images here
          </h2>
          <p className="mt-1 text-xs text-slate-500">
            Supports JPG, JPEG, and PNG formats up to 16 MB each
          </p>

          <div className="mt-5 flex flex-wrap items-center justify-center gap-3">
            <button
              type="button"
              onClick={() => fileInputRef.current?.click()}
              disabled={analyzing}
              className="btn-primary"
            >
              <ImageIcon className="h-4 w-4" />
              <span>{selectedImages.length > 0 ? 'Add More Images' : 'Upload Images'}</span>
            </button>
            <button
              type="button"
              onClick={openCamera}
              disabled={analyzing}
              className="btn-secondary"
            >
              <Camera className="h-4 w-4" />
              <span>Capture with Camera</span>
            </button>
          </div>

          <input
            ref={fileInputRef}
            type="file"
            multiple
            accept=".jpg,.jpeg,.png,image/jpeg,image/png"
            className="hidden"
            onChange={(e) => addFiles(e.target.files)}
          />
        </div>

        {selectedImages.length > 0 && (
          <div className="mt-6 space-y-3">
            <div className="flex items-center justify-between">
              <p className="text-sm font-semibold text-slate-800">
                Selected Meal Images ({selectedImages.length})
              </p>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => fileInputRef.current?.click()}
                  disabled={analyzing}
                  className="inline-flex items-center gap-1 rounded-lg border border-brand-200 bg-brand-50 px-2.5 py-1 text-xs font-semibold text-brand-700 hover:bg-brand-100"
                >
                  <Plus className="h-3.5 w-3.5" />
                  <span>Add Image</span>
                </button>
                <button
                  type="button"
                  onClick={clearAllImages}
                  disabled={analyzing}
                  className="inline-flex items-center gap-1 rounded-lg border border-rose-200 px-2.5 py-1 text-xs font-semibold text-rose-600 hover:bg-rose-50"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                  <span>Clear All</span>
                </button>
              </div>
            </div>

            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {selectedImages.map((img, index) => (
                <div
                  key={img.id}
                  className="group relative overflow-hidden rounded-2xl border border-slate-200 bg-slate-50"
                >
                  <img
                    src={img.previewUrl}
                    alt={img.file.name}
                    className="h-44 w-full object-cover"
                  />
                  <button
                    type="button"
                    onClick={() => removeImage(img.id)}
                    disabled={analyzing}
                    aria-label={`Remove ${img.file.name}`}
                    className="absolute right-2.5 top-2.5 inline-flex items-center gap-1 rounded-lg bg-white/95 px-2 py-1 text-xs font-semibold text-rose-600 shadow-sm hover:bg-rose-50"
                  >
                    <X className="h-3.5 w-3.5" />
                    <span>Remove</span>
                  </button>
                  <div className="flex items-center justify-between border-t border-slate-200 bg-white px-3 py-2 text-xs">
                    <span className="truncate font-medium text-slate-700">
                      #{index + 1} {img.file.name}
                    </span>
                    <span className="ml-2 shrink-0 text-slate-400">
                      {(img.file.size / 1024).toFixed(0)} KB
                    </span>
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>

      {/* Text Input Option */}
      <div className="card p-6 sm:p-7">
        <div className="mb-3 flex items-center gap-2.5">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-brand-100 text-brand-700">
            <FileText className="h-4.5 w-4.5" />
          </div>
          <div>
            <h2 className="text-base font-semibold text-slate-900">
              Text Format Food Input <span className="text-xs font-normal text-slate-400">(use with or without images)</span>
            </h2>
            <p className="text-xs text-slate-500">
              Type food names with optional quantities or gram weights separated by commas, &quot;and&quot;, or new lines.
            </p>
          </div>
        </div>

        <textarea
          rows={3}
          value={foodText}
          onChange={(e) => setFoodText(e.target.value)}
          placeholder="e.g., 2 boiled eggs, 150g steamed rice, 1 bowl dal, 2 chapati, vegetable salad"
          className="input-field resize-y"
        />

        <div className="mt-2.5 flex flex-wrap items-center gap-2">
          <span className="text-xs font-medium text-slate-500">Quick examples:</span>
          {[
            '2 boiled eggs, 2 toast, cooked bacon 40g',
            '150g steamed rice, 1 bowl dal, 2 chapati, cucumber',
            '200g chicken curry, 150g steamed rice, vegetable salad',
          ].map((sample) => (
            <button
              key={sample}
              type="button"
              onClick={() => setFoodText(sample)}
              className="rounded-lg border border-emerald-200 bg-brand-50/60 px-2.5 py-1 text-xs font-medium text-brand-800 hover:bg-brand-100"
            >
              {sample}
            </button>
          ))}
        </div>
      </div>

      {/* User Inputs for Portion & Meal Context */}
      <div className="card p-6 sm:p-7">
        <div className="mb-4 flex items-center gap-2.5">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-brand-100 text-brand-700">
            <UtensilsCrossed className="h-4.5 w-4.5" />
          </div>
          <div>
            <h2 className="text-base font-semibold text-slate-900">Portion &amp; Meal Details</h2>
            <p className="text-xs text-slate-500">
              Your inputs scale calorie and macronutrient estimates accurately instead of assuming standard portions.
            </p>
          </div>
        </div>

        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          <div>
            <label className="mb-1.5 block text-xs font-semibold uppercase tracking-wide text-slate-600">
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
            <label className="mb-1.5 block text-xs font-semibold uppercase tracking-wide text-slate-600">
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

          <div>
            <label className="mb-1.5 block text-xs font-semibold uppercase tracking-wide text-slate-600">
              Number of Servings
            </label>
            <input
              type="number"
              min={0.1}
              max={50}
              step={0.5}
              value={servings}
              onChange={(e) => setServings(e.target.value)}
              placeholder="1"
              className="input-field"
            />
          </div>

          <div>
            <label className="mb-1.5 block text-xs font-semibold uppercase tracking-wide text-slate-600">
              Portion Size (grams){' '}
              <span className="font-normal lowercase text-slate-400">(optional)</span>
            </label>
            <input
              type="number"
              min={1}
              max={5000}
              step={5}
              value={portionGrams}
              onChange={(e) => setPortionGrams(e.target.value)}
              placeholder="Auto-estimate from image (or enter grams)"
              className="input-field"
            />
          </div>

          <div className="sm:col-span-2">
            <label className="mb-1.5 block text-xs font-semibold uppercase tracking-wide text-slate-600">
              Meal Title <span className="font-normal lowercase text-slate-400">(optional)</span>
            </label>
            <input
              type="text"
              value={mealName}
              onChange={(e) => setMealName(e.target.value)}
              placeholder="e.g., Sunday Lunch Thali"
              className="input-field"
            />
          </div>

          <div className="sm:col-span-2 lg:col-span-3">
            <label className="mb-1.5 block text-xs font-semibold uppercase tracking-wide text-slate-600">
              Optional Food Description
            </label>
            <textarea
              rows={2}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="e.g., Homemade rice, chicken curry with light oil, 1 boiled egg, and fresh salad"
              className="input-field resize-none"
            />
          </div>
        </div>

        <div className="mt-6 flex flex-wrap items-center justify-between gap-3 border-t border-slate-100 pt-5">
          <p className="text-xs text-slate-500">
            Results are automatically analyzed from your uploaded image(s) and/or text input and saved to meal history.
          </p>
          <button
            type="button"
            onClick={handleAnalyze}
            disabled={analyzing || (selectedImages.length === 0 && !foodText.trim())}
            className="btn-primary px-6 py-3"
          >
            {analyzing ? (
              <>
                <div className="h-4 w-4 animate-spin rounded-full border-2 border-white border-t-transparent" />
                <span>Analyzing Meal...</span>
              </>
            ) : (
              <>
                <Sparkles className="h-4 w-4" />
                <span>
                  {selectedImages.length > 1
                    ? `Analyze ${selectedImages.length} Images${foodText.trim() ? ' + Text' : ''}`
                    : selectedImages.length === 1 && foodText.trim()
                      ? 'Analyze Image + Text'
                      : foodText.trim() && selectedImages.length === 0
                        ? 'Analyze Text Meal'
                        : 'Analyze Meal Nutrition'}
                </span>
              </>
            )}
          </button>
        </div>
      </div>

      {/* Pipeline Explanation */}
      <div className="card p-6">
        <h3 className="text-sm font-semibold text-slate-900">How NutriVision Analyzes Your Meal</h3>
        <div className="mt-4 grid gap-3 sm:grid-cols-4">
          {[
            ['1. Preprocess', 'OpenCV bilateral denoising & adaptive lighting normalization.'],
            ['2. Multi-Detect', 'YOLO food detection localizes each dish across all uploaded photos.'],
            ['3. Classify', 'MobileNetV2 classifies each cropped region with confidence scores.'],
            ['4. Calculate', 'Scales USDA FoodData Central nutrients by your portion grams & servings.'],
          ].map(([title, desc]) => (
            <div key={title} className="rounded-xl bg-brand-50/50 p-3.5">
              <p className="text-xs font-bold text-brand-800">{title}</p>
              <p className="mt-1 text-xs text-slate-600">{desc}</p>
            </div>
          ))}
        </div>
      </div>

      {/* Camera Modal */}
      {cameraOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 p-4">
          <div className="card w-full max-w-lg overflow-hidden p-5">
            <div className="mb-3 flex items-center justify-between">
              <h3 className="font-semibold text-slate-900">Capture Meal Photo</h3>
              <button
                type="button"
                onClick={() => {
                  stopCameraStream();
                  setCameraOpen(false);
                }}
                className="rounded-lg p-1 text-slate-400 hover:bg-slate-100"
              >
                <X className="h-5 w-5" />
              </button>
            </div>
            <video
              ref={videoRef}
              autoPlay
              playsInline
              className="aspect-video w-full rounded-xl bg-black object-cover"
            />
            <div className="mt-4 flex justify-end gap-3">
              <button
                type="button"
                onClick={() => {
                  stopCameraStream();
                  setCameraOpen(false);
                }}
                className="btn-secondary"
              >
                Cancel
              </button>
              <button type="button" onClick={capturePhoto} className="btn-primary">
                <Camera className="h-4 w-4" />
                <span>Add Photo</span>
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
