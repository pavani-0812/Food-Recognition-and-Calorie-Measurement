import {
  ResponsiveContainer,
  PieChart,
  Pie,
  Cell,
  Tooltip,
  Legend,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  AreaChart,
  Area,
} from 'recharts';

const MACRO_COLORS = {
  Protein: '#16a34a',
  Carbs: '#0ea5e9',
  Fat: '#f59e0b',
};

export function MacronutrientPieChart({ totals }) {
  const protein = Number(totals?.protein || 0);
  const carbs = Number(totals?.carbs || 0);
  const fat = Number(totals?.fat || 0);

  const data = [
    { name: 'Protein', value: Number(protein.toFixed(1)), kcal: Math.round(protein * 4) },
    { name: 'Carbs', value: Number(carbs.toFixed(1)), kcal: Math.round(carbs * 4) },
    { name: 'Fat', value: Number(fat.toFixed(1)), kcal: Math.round(fat * 9) },
  ].filter((d) => d.value > 0);

  if (data.length === 0) {
    return (
      <div className="flex h-64 items-center justify-center text-sm text-slate-400">
        No macronutrient data available yet.
      </div>
    );
  }

  return (
    <div className="h-64 w-full">
      <ResponsiveContainer width="100%" height="100%">
        <PieChart>
          <Pie
            data={data}
            dataKey="value"
            nameKey="name"
            cx="50%"
            cy="50%"
            innerRadius={52}
            outerRadius={84}
            paddingAngle={4}
          >
            {data.map((entry) => (
              <Cell key={entry.name} fill={MACRO_COLORS[entry.name]} />
            ))}
          </Pie>
          <Tooltip
            formatter={(val, name, props) => [`${val} g (${props.payload.kcal} kcal)`, name]}
            contentStyle={{ borderRadius: '12px', border: '1px solid #dcfce7' }}
          />
          <Legend />
        </PieChart>
      </ResponsiveContainer>
    </div>
  );
}

export function FoodContributionChart({ items = [] }) {
  const data = items.map((it) => ({
    name: it.food_name.length > 16 ? `${it.food_name.slice(0, 14)}…` : it.food_name,
    calories: Number(it.nutrition?.calories || 0),
    protein: Number(it.nutrition?.protein || 0),
    carbs: Number(it.nutrition?.carbs || 0),
    fat: Number(it.nutrition?.fat || 0),
  }));

  if (data.length === 0) {
    return (
      <div className="flex h-64 items-center justify-center text-sm text-slate-400">
        Add or detect food items to view their contribution.
      </div>
    );
  }

  return (
    <div className="h-64 w-full">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} margin={{ top: 10, right: 16, left: -10, bottom: 10 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
          <XAxis dataKey="name" tick={{ fontSize: 11, fill: '#475569' }} />
          <YAxis tick={{ fontSize: 11, fill: '#475569' }} />
          <Tooltip contentStyle={{ borderRadius: '12px', border: '1px solid #dcfce7' }} />
          <Legend />
          <Bar dataKey="calories" name="Calories (kcal)" fill="#16a34a" radius={[6, 6, 0, 0]} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

export function WeeklyCalorieChart({ data = [] }) {
  return (
    <div className="h-64 w-full">
      <ResponsiveContainer width="100%" height="100%">
        <AreaChart data={data} margin={{ top: 10, right: 16, left: -10, bottom: 0 }}>
          <defs>
            <linearGradient id="calorieGrad" x1="0" y1="0" x2="0" y2="1">
              <stop offset="5%" stopColor="#16a34a" stopOpacity={0.28} />
              <stop offset="95%" stopColor="#16a34a" stopOpacity={0.02} />
            </linearGradient>
          </defs>
          <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
          <XAxis dataKey="label" tick={{ fontSize: 12, fill: '#64748b' }} />
          <YAxis tick={{ fontSize: 12, fill: '#64748b' }} />
          <Tooltip
            formatter={(val) => [`${val} kcal`, 'Calories']}
            contentStyle={{ borderRadius: '12px', border: '1px solid #dcfce7' }}
          />
          <Area
            type="monotone"
            dataKey="calories"
            stroke="#16a34a"
            strokeWidth={2.5}
            fill="url(#calorieGrad)"
          />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}
