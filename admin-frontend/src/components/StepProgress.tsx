import React from "react";
import { motion } from "motion/react";
import { Check, AlertTriangle } from "lucide-react";
import type { WorkflowNode } from "../types";

interface StepProgressProps {
  nodes: WorkflowNode[];
  currentOrder: number;
  overdueNodeIds?: number[];
  compact?: boolean;
}

export default function StepProgress({
  nodes,
  currentOrder,
  overdueNodeIds = [],
  compact = false,
}: StepProgressProps) {
  const sortedNodes = [...nodes].sort((a, b) => a.node_order - b.node_order);

  return (
    <div className={`flex items-center ${compact ? "gap-1" : "gap-2"}`}>
      {sortedNodes.map((node, idx) => {
        const isCompleted = node.node_order < currentOrder;
        const isCurrent = node.node_order === currentOrder;
        const isOverdue = overdueNodeIds.includes(node.id);
        const isFuture = node.node_order > currentOrder;
        const isLast = idx === sortedNodes.length - 1;

        return (
          <React.Fragment key={node.id}>
            {/* 圆点 */}
            <div className="flex flex-col items-center gap-1.5 flex-shrink-0">
              <motion.div
                initial={isCurrent ? { scale: 0.8 } : false}
                animate={isCurrent ? { scale: 1 } : {}}
                className={`relative w-9 h-9 rounded-full flex items-center justify-center transition-all ${
                  isCompleted
                    ? "bg-green-500 text-white"
                    : isCurrent
                    ? isOverdue
                      ? "bg-red-500 text-white party-pulse"
                      : "bg-[#1564c3] text-white party-pulse"
                    : isOverdue
                    ? "bg-red-100 text-red-500 border-2 border-red-300"
                    : "bg-gray-100 text-gray-400 border-2 border-gray-200"
                }`}
              >
                {isCompleted ? (
                  <Check className="w-4 h-4" />
                ) : isOverdue ? (
                  <AlertTriangle className="w-4 h-4" />
                ) : (
                  <span className="text-xs font-bold">{node.node_order}</span>
                )}
              </motion.div>

              {/* 节点名 */}
              {!compact && (
                <div className="text-center max-w-[80px]">
                  <p className={`text-[10px] font-medium leading-tight ${
                    isCurrent ? "text-[#1564c3]" : isCompleted ? "text-green-600" : isOverdue ? "text-red-500" : "text-gray-400"
                  }`}>
                    {node.node_name}
                  </p>
                  {isCurrent && !isOverdue && (
                    <span className="text-[9px] text-[#1564c3] font-bold">● 当前</span>
                  )}
                  {isOverdue && (
                    <span className="text-[9px] text-red-500 font-bold overdue-blink">● 逾期</span>
                  )}
                </div>
              )}
            </div>

            {/* 连线 */}
            {!isLast && (
              <div className={`flex-1 h-0.5 rounded-full mx-1 ${
                isCompleted ? "bg-green-400" : "bg-gray-200"
              }`} style={{ minHeight: "2px" }} />
            )}
          </React.Fragment>
        );
      })}
    </div>
  );
}
