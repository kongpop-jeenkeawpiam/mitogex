import React from 'react';
import type { PipelineStep } from '../../types/api';
import { buildDefaultSteps } from '../../utils/pipelineDeps';

interface RouteMapStepperProps {
  steps?: PipelineStep[] | null;
  orientation: 'vertical' | 'horizontal';
  variant?: 'rail' | 'light';
  onStepClick?: (step: PipelineStep) => void;
}

/**
 * 9-stop Route-Map pipeline stepper matching route-map.html:
 * - Completed: solid filled disc
 * - Running: ringed hollow/brand disc with bold label + active line up to this stop
 * - Pending/Skipped: muted ringed disc
 * - Failed: red-ringed X stop
 */
export const RouteMapStepper: React.FC<RouteMapStepperProps> = ({
  steps,
  orientation,
  variant = 'rail',
  onStepClick,
}) => {
  const ordered = buildDefaultSteps(steps);
  const count = ordered.length;

  // Determine active progress line index (last completed or currently running stop)
  let progressIdx = -1;
  ordered.forEach((step, idx) => {
    if (step.status === 'completed' || step.status === 'running' || step.status === 'failed') {
      progressIdx = idx;
    }
  });

  if (orientation === 'vertical') {
    const stepGap = 27;
    const topY = 14;
    const totalHeight = topY * 2 + (count - 1) * stepGap;
    const x = 14;
    const endY = topY + (count - 1) * stepGap;
    const activeEndY = progressIdx >= 0 ? topY + progressIdx * stepGap : topY;
    const isRail = variant === 'rail';

    const lineBg = isRail ? '#FFFFFF' : '#DDE4F5';
    const lineActive = isRail ? '#FFFFFF' : '#355BF1';
    const textInk = isRail ? '#FFFFFF' : '#14245C';
    const hollowFill = isRail ? '#355BF1' : '#FFFFFF';
    const ringStroke = isRail ? '#FFFFFF' : '#14245C';

    return (
      <svg
        width="100%"
        viewBox={`0 0 228 ${totalHeight}`}
        role="list"
        aria-label="Pipeline route map steps"
        style={{ display: 'block', overflow: 'visible' }}
      >
        {/* Background rail */}
        <line
          x1={x}
          x2={x}
          y1={topY}
          y2={endY}
          stroke={lineBg}
          strokeOpacity={isRail ? 0.42 : 1}
          strokeWidth={5}
          strokeLinecap="round"
        />
        {/* Active progress rail */}
        {progressIdx >= 0 && (
          <line
            x1={x}
            x2={x}
            y1={topY}
            y2={activeEndY}
            stroke={lineActive}
            strokeWidth={5}
            strokeLinecap="round"
          />
        )}

        {ordered.map((step, idx) => {
          const cy = topY + idx * stepGap;
          const isDone = step.status === 'completed';
          const isRunning = step.status === 'running';
          const isFailed = step.status === 'failed';
          const isSkipped = step.status === 'skipped' || step.status === 'cancelled';

          const fill = isDone
            ? isRail
              ? '#FFFFFF'
              : '#14245C'
            : isFailed
              ? '#DC2626'
              : hollowFill;
          const stroke = isFailed ? '#FCA5A5' : ringStroke;
          const textOpacity = isDone || isRunning || isFailed ? 1 : isSkipped ? 0.58 : 0.82;
          const fontWeight = isRunning || isFailed ? 700 : 400;

          return (
            <g
              key={step.key}
              role="listitem"
              style={{ cursor: onStepClick ? 'pointer' : 'default' }}
              onClick={onStepClick ? () => onStepClick(step) : undefined}
            >
              <circle
                cx={x}
                cy={cy}
                r={7}
                fill={fill}
                stroke={stroke}
                strokeWidth={3}
                strokeDasharray={isSkipped ? '2 2' : undefined}
              />
              {isFailed && (
                <path
                  d={`M ${x - 3} ${cy - 3} L ${x + 3} ${cy + 3} M ${x + 3} ${cy - 3} L ${x - 3} ${cy + 3}`}
                  stroke="#FFFFFF"
                  strokeWidth={2}
                  strokeLinecap="round"
                />
              )}
              <text
                x={32}
                y={cy + 5}
                fill={textInk}
                fontSize={14}
                fontWeight={fontWeight}
                opacity={textOpacity}
              >
                {step.label}
                {isSkipped ? ' (skipped)' : ''}
              </text>
            </g>
          );
        })}
      </svg>
    );
  }

  // Horizontal layout for Live Run Monitor
  const width = 1040;
  const height = 96;
  const padX = 48;
  const lineY = 34;
  const spacing = count > 1 ? (width - padX * 2) / (count - 1) : 0;
  const activeEndX = progressIdx >= 0 ? padX + progressIdx * spacing : padX;

  return (
    <div style={{ width: '100%', overflowX: 'auto' }}>
      <svg
        width="100%"
        viewBox={`0 0 ${width} ${height}`}
        style={{ minWidth: 740, display: 'block' }}
        role="list"
        aria-label="Horizontal pipeline progress route map"
      >
        <line
          x1={padX}
          x2={width - padX}
          y1={lineY}
          y2={lineY}
          stroke="#DDE4F5"
          strokeWidth={8}
          strokeLinecap="round"
        />
        {progressIdx >= 0 && (
          <line
            x1={padX}
            x2={activeEndX}
            y1={lineY}
            y2={lineY}
            stroke="#355BF1"
            strokeWidth={8}
            strokeLinecap="round"
          />
        )}

        {ordered.map((step, idx) => {
          const cx = padX + idx * spacing;
          const isDone = step.status === 'completed';
          const isRunning = step.status === 'running';
          const isFailed = step.status === 'failed';
          const isSkipped = step.status === 'skipped' || step.status === 'cancelled';

          const circleFill = isDone ? '#355BF1' : isFailed ? '#DC2626' : '#FFFFFF';
          const circleStroke = isFailed ? '#9B1C1C' : isRunning || isDone ? '#14245C' : '#8A94AD';

          return (
            <g
              key={step.key}
              role="listitem"
              style={{ cursor: onStepClick ? 'pointer' : 'default' }}
              onClick={onStepClick ? () => onStepClick(step) : undefined}
            >
              <circle
                cx={cx}
                cy={lineY}
                r={isRunning || isFailed ? 10 : 8}
                fill={circleFill}
                stroke={circleStroke}
                strokeWidth={isRunning || isFailed ? 4 : 3}
                strokeDasharray={isSkipped ? '3 2' : undefined}
              />
              {isDone && (
                <path
                  d={`M ${cx - 3.5} ${lineY} L ${cx - 1} ${lineY + 2.8} L ${cx + 4} ${lineY - 2.8}`}
                  fill="none"
                  stroke="#FFFFFF"
                  strokeWidth={2.2}
                  strokeLinecap="round"
                  strokeLinejoin="round"
                />
              )}
              {isFailed && (
                <path
                  d={`M ${cx - 3.5} ${lineY - 3.5} L ${cx + 3.5} ${lineY + 3.5} M ${cx + 3.5} ${lineY - 3.5} L ${cx - 3.5} ${lineY + 3.5}`}
                  stroke="#FFFFFF"
                  strokeWidth={2.2}
                  strokeLinecap="round"
                />
              )}
              <text
                x={cx}
                y={64}
                textAnchor="middle"
                fontSize={12}
                fontWeight={isRunning || isFailed ? 700 : 500}
                fill={isFailed ? '#9B1C1C' : isSkipped ? '#5A668A' : '#14245C'}
              >
                {step.label.length > 18 ? `${step.label.slice(0, 16)}…` : step.label}
              </text>
              <text
                x={cx}
                y={82}
                textAnchor="middle"
                fontSize={11}
                fill="#5A668A"
              >
                {step.status}
              </text>
            </g>
          );
        })}
      </svg>
    </div>
  );
};
