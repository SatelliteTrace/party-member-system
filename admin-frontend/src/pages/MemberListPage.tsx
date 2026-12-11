import React from "react";
import { Link } from "react-router-dom";
import { User, Database, Phone, Mail } from "lucide-react";
import { useWorkflowStore } from "../store/useWorkflowStore";

export default function MemberListPage() {
  const { members, instances } = useWorkflowStore();

  return (
    <div className="p-6 max-w-5xl mx-auto">
      <div className="mb-4">
        <h1 className="text-xl font-bold text-gray-800">党员名册</h1>
        <p className="text-sm text-gray-500 mt-0.5">
          共 {members.length} 名党员/发展对象 · 数据来源：党建问答系统实时数据库
        </p>
      </div>

      {/* 数据来源提示 */}
      <div className="bg-blue-50 border border-blue-200 rounded-lg p-3 mb-4 flex items-center gap-2">
        <Database className="w-4 h-4 text-blue-500" />
        <p className="text-xs text-blue-700">
          以下数据来自党建问答系统实际数据库。请通过“党员档案管理”上传党员信息表，完成账号、档案和入党流程的统一创建。
        </p>
      </div>

      {/* 党员卡片列表 */}
      <div className="grid grid-cols-2 gap-4">
        {members.map((member) => {
          const instance = instances.find((i) => i.id === member.active_instance_id);
          return (
            <div
              key={member.id}
              className="bg-white border border-slate-200 rounded-xl p-4 hover:shadow-md transition-shadow"
            >
              <div className="flex items-start gap-3">
                <div className="w-10 h-10 rounded-full bg-[#1564c3]/10 flex items-center justify-center flex-shrink-0">
                  <User className="w-5 h-5 text-[#1564c3]" />
                </div>
                <div className="flex-1 min-w-0">
                  <div className="flex items-center gap-2">
                    <h3 className="text-sm font-bold text-gray-800">{member.name}</h3>
                    <span className="text-[10px] text-gray-400">{member.gender}</span>
                  </div>
                  <p className="text-xs text-gray-500 mt-0.5">{member.department}</p>

                  <div className="mt-2 space-y-1">
                    <div className="flex items-center gap-1.5 text-[10px] text-gray-400">
                      <Phone className="w-3 h-3" />
                      {member.phone}
                    </div>
                    <div className="flex items-center gap-1.5 text-[10px] text-gray-400">
                      <Mail className="w-3 h-3" />
                      {member.email}
                    </div>
                  </div>

                  {/* 当前阶段 */}
                  <div className="mt-3 flex items-center gap-2">
                    <span className="text-[10px] text-gray-400">当前阶段：</span>
                    <span className="text-xs font-medium text-[#1564c3]">
                      {member.current_stage === "DEVELOPMENT_CANDIDATE" ? "发展对象" :
                       member.current_stage === "ACTIVATE_CANDIDATE" ? "入党积极分子" :
                       member.current_stage === "PREPARATORY_MEMBER" ? "预备党员" :
                       member.current_stage === "FULL_MEMBER" ? "正式党员" :
                       member.current_stage || "—"}
                    </span>
                  </div>

                  {/* 数据来源标注 */}
                  <div className="mt-2">
                    <span className="text-[9px] text-gray-400 bg-slate-50 px-1.5 py-0.5 rounded">
                      📄 党员信息表导入
                    </span>
                  </div>

                  {/* 查看流程 */}
                  {instance && (
                    <Link
                      to={`/workflow/${instance.id}`}
                      className="mt-3 inline-block text-xs text-[#1564c3] font-medium hover:underline"
                    >
                      查看发展流程 →
                    </Link>
                  )}
                </div>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
