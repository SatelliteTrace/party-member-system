import React from "react";
import { motion } from "motion/react";
import { Link } from "react-router-dom";

interface StatCardProps {
  label: string;
  value: number;
  icon: React.ReactNode;
  level: "blue" | "amber" | "red" | "green";
  linkTo?: string;
  sublabel?: string;
}

const LEVEL_STYLES = {
  blue: { bar: "bg-[#1564c3]", bg: "bg-[#1564c3]/5", text: "text-[#1564c3]" },
  amber: { bar: "bg-amber-500", bg: "bg-amber-50", text: "text-amber-600" },
  red: { bar: "bg-red-500", bg: "bg-red-50", text: "text-red-600" },
  green: { bar: "bg-green-500", bg: "bg-green-50", text: "text-green-600" },
};

export default function StatCard({ label, value, icon, level, linkTo, sublabel }: StatCardProps) {
  const styles = LEVEL_STYLES[level];
  const showBadge = value > 0;

  const content = (
    <motion.div
      whileHover={{ y: -2 }}
      className={`relative ${styles.bg} border border-slate-200 rounded-xl p-4 overflow-hidden cursor-pointer transition-shadow hover:shadow-md`}
    >
      {/* 左侧色条 */}
      <div className={`absolute left-0 top-0 bottom-0 w-1 ${styles.bar}`} />

      <div className="flex items-start justify-between pl-2">
        <div>
          <p className="text-xs text-gray-500 font-medium">{label}</p>
          <p className={`text-2xl font-bold mt-1 ${styles.text}`}>{value}</p>
          {sublabel && <p className="text-[10px] text-gray-400 mt-0.5">{sublabel}</p>}
        </div>
        <div className={`${styles.text} opacity-60`}>{icon}</div>
      </div>

      {/* 右上角红点 */}
      {showBadge && level !== "green" && (
        <span className="absolute top-2 right-2 w-2 h-2 rounded-full bg-red-500 animate-pulse" />
      )}
    </motion.div>
  );

  if (linkTo) {
    return <Link to={linkTo}>{content}</Link>;
  }
  return content;
}
