import './reader.css'

// message and retryLabel are resolved by the parent: a child calling useMe() would restart the failed /api/me query
export function ScreenError({ message, retryLabel, onRetry }: { message: string; retryLabel: string; onRetry: () => void }) {
  return (
    <section className="screen screen-error" role="alert">
      <p>{message || 'Something went wrong'}</p>
      <button className="screen-error__btn tap" aria-label={retryLabel || 'Retry'} onClick={onRetry}>
        ↻
      </button>
    </section>
  )
}
