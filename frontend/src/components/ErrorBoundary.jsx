import { Component } from 'react';

/**
 * Error boundary that catches render errors in child components.
 * Prevents a single chart crash from taking down the entire UI.
 */
class ErrorBoundary extends Component {
  constructor(props) {
    super(props);
    this.state = { hasError: false, error: null };
  }

  static getDerivedStateFromError(error) {
    return { hasError: true, error };
  }

  componentDidCatch(error, errorInfo) {
    console.error(`[ErrorBoundary] ${this.props.name || 'Component'} crashed:`, error, errorInfo);
  }

  render() {
    if (this.state.hasError) {
      return (
        <div className="flex items-center justify-center h-full">
          <div className="text-center px-4">
            <span className="material-symbols-outlined text-red-400 text-[32px] mb-2 block">warning</span>
            <p className="text-red-400 text-sm font-medium">
              {this.props.name || 'Component'} failed to render
            </p>
            <p className="text-slate-500 text-xs mt-1 max-w-xs">
              {this.state.error?.message || 'An unexpected error occurred'}
            </p>
          </div>
        </div>
      );
    }

    return this.props.children;
  }
}

export default ErrorBoundary;
