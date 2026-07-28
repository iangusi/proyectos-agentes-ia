interface Props {
  chapterCount: number;
  value: number;
  onChange: (value: number) => void;
  disabled?: boolean;
}

export function SelectorProgresoLectura({ chapterCount, value, onChange, disabled }: Props) {
  return (
    <div className="selector-progreso">
      <label htmlFor="progreso-lectura">
        Progreso de lectura: capítulo {value} / {chapterCount}
      </label>
      <input
        id="progreso-lectura"
        type="range"
        min={0}
        max={Math.max(chapterCount, 0)}
        value={value}
        disabled={disabled || chapterCount === 0}
        onChange={(e) => onChange(Number(e.target.value))}
      />
    </div>
  );
}
