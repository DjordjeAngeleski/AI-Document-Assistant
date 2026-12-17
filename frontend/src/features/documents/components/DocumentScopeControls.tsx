import type {
  DocumentSelection,
  SelectionMode,
} from '../hooks/useDocumentSelection'

interface DocumentScopeControlsProps {
  selection: DocumentSelection
}

export function DocumentScopeControls({
  selection,
}: DocumentScopeControlsProps) {
  const options: {
    value: SelectionMode
    label: string
  }[] = [
    {
      value: 'all',
      label: `All (${selection.readyCount})`,
    },
    {
      value: 'selected',
      label: `Selected (${selection.selectedIds.length})`,
    },
  ]

  return (
    <div
      role="group"
      aria-label="Document search scope"
      className="flex shrink-0 gap-1 whitespace-nowrap rounded-lg bg-muted p-1"
    >
      {options.map(option => (
        <button
          key={option.value}
          type="button"
          aria-pressed={selection.mode === option.value}
          onClick={() => selection.setMode(option.value)}
          className={`grow rounded-md px-2 py-2 text-xs
            font-medium transition-colors ${
              selection.mode === option.value
                ? 'bg-background text-primary shadow-sm'
                : 'text-muted-foreground hover:bg-background/70 hover:text-foreground'
            }`}
        >
          {option.label}
        </button>
      ))}
    </div>
  )
}