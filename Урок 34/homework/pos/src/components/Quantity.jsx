export default function Quantity({ value, max, isWeight, onChange }) {
  function save(event) {
    const number = Number(event.target.value)
    const isRight = isWeight ? number >= 0 : number >= 0 && number % 1 === 0
    if (event.target.value === '' || !isRight) event.target.value = value
    else if (number !== value) onChange(Math.min(number, max))
  }

  return (
    <div className="quantity">
      <button
        type="button"
        aria-label="Менше"
        onClick={() => onChange(Math.max(value - 1, 0))}
      >
        −
      </button>
      <input
        key={value}
        type="number"
        aria-label="Кількість"
        defaultValue={value}
        step={isWeight ? '0.001' : '1'}
        min="0"
        onBlur={save}
        onKeyDown={(e) => e.key === 'Enter' && e.target.blur()}
      />
      <button
        type="button"
        aria-label="Більше"
        onClick={() => onChange(Math.min(value + 1, max))}
        disabled={value >= max}
      >
        +
      </button>
    </div>
  )
}
