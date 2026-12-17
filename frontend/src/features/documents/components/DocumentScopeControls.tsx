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
      className="flex gap-1 rounded-lg bg-muted p-1"
    >
      {options.map(option => (
        <button
          key={option.value}
          type="button"
          aria-pressed={selection.mode === option.value}
          onClick={() => selection.setMode(option.value)}
          className={`flex-1 rounded-md px-2 py-1.5 text-xs
            font-medium transition-colors ${
              selection.mode === option.value
                ? 'bg-background text-primary shadow-sm'
                : 'text-muted-foreground hover:text-foreground'
            }`}
        >
          {option.label}
        </button>
      ))}
    </div>
  )
}