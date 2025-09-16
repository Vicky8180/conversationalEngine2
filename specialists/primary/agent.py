
#specialists/primary/agent.py
from typing import Dict, List, Optional, Any, Union
from common.gemini_client import get_gemini_client
from common.models import Checkpoint

class AgentResultProcessor:
    """Enhanced agent result processing with focus on clinical relevance"""

    @staticmethod
    def process_results(sync_results: Optional[Any] = None, async_results: Optional[Any] = None) -> Dict[str, Any]:
        """Process both sync and async results with enhanced clinical context"""
        processed = {
            "clinical_insights": [],
            "medication_info": [],
            "lifestyle_recommendations": [],
            "diagnostic_info": [],
            "actions_required": [],
            "requires_human": False,
            "human_reason": "",
            "collected_inputs": {},
            "has_critical": False,
            "confidence_level": "medium",
            "key_findings": []
        }

        # Process sync results
        if sync_results:
            AgentResultProcessor._extract_sync_data(sync_results, processed)

        # Process async results
        if async_results:
            AgentResultProcessor._extract_async_data(async_results, processed)

        # Calculate overall confidence
        processed["confidence_level"] = AgentResultProcessor._calculate_confidence(processed)

        return processed

    @staticmethod
    def _extract_sync_data(results: Any, processed: Dict[str, Any]):
        """Extract and categorize clinical information from sync results"""
        try:
            data_list = []
            if isinstance(results, list):
                data_list = results
            elif isinstance(results, dict):
                data_list = list(results.values()) if results else []
            else:
                return

            for item in data_list:
                if not isinstance(item, dict):
                    continue

                agent_name = AgentResultProcessor._get_agent_name(item)
                message = item.get("message_to_user", "")
                payload = item.get("result_payload", {})

                # Handle human intervention with more context
                if "human" in agent_name.lower() or payload.get("requires_human"):
                    processed["requires_human"] = True
                    processed["human_reason"] = message or payload.get("recommended_action", "Human assistance needed")
                    processed["has_critical"] = True

                # Collect inputs for checkpoints with validation
                if "collected_inputs" in payload:
                    for key, value in payload["collected_inputs"].items():
                        if value and str(value).strip():  # Only store non-empty values
                            processed["collected_inputs"][key] = value

                # Categorize insights by clinical relevance
                if message or payload:
                    AgentResultProcessor._categorize_clinical_data(agent_name, message, payload, processed)

                # Track critical actions
                if item.get("action_required") or any(word in agent_name.lower() for word in ["urgent", "critical", "emergency"]):
                    processed["actions_required"].append({
                        "agent": agent_name,
                        "message": message,
                        "priority": "high" if any(word in agent_name.lower() for word in ["urgent", "critical", "emergency"]) else "normal"
                    })

        except Exception:
            pass  # Silently handle errors

    @staticmethod
    def _categorize_clinical_data(agent_name: str, message: str, payload: Dict[str, Any], processed: Dict[str, Any]):
        """Categorize clinical data into appropriate buckets"""
        content = message or AgentResultProcessor._extract_from_payload(payload)
        if not content:
            return

        category = AgentResultProcessor._get_clinical_category(agent_name)
        clinical_data = {
            "source": agent_name.replace('_', ' ').title(),
            "content": content,
            "confidence": payload.get("confidence", "medium"),
            "timestamp": payload.get("timestamp", "")
        }

        # Store in appropriate category
        if category == "clinical":
            processed["clinical_insights"].append(clinical_data)
        elif category == "medication":
            processed["medication_info"].append(clinical_data)
        elif category == "lifestyle":
            processed["lifestyle_recommendations"].append(clinical_data)
        elif category == "diagnostic":
            processed["diagnostic_info"].append(clinical_data)

        # Extract key findings
        if payload.get("key_findings"):
            findings = payload["key_findings"]
            if isinstance(findings, list):
                processed["key_findings"].extend(findings[:3])  # Limit to top 3
            else:
                processed["key_findings"].append(str(findings))

    @staticmethod
    def _get_clinical_category(agent_name: str) -> str:
        """Enhanced clinical categorization"""
        name_lower = agent_name.lower()

        if any(word in name_lower for word in ["symptom", "assessment", "diagnosis", "clinical"]):
            return "clinical"
        elif any(word in name_lower for word in ["medication", "drug", "prescription", "dosage"]):
            return "medication"
        elif any(word in name_lower for word in ["nutrition", "diet", "lifestyle", "exercise", "sleep"]):
            return "lifestyle"
        elif any(word in name_lower for word in ["lab", "test", "diagnostic", "scan", "result"]):
            return "diagnostic"
        else:
            return "general"

    @staticmethod
    def _calculate_confidence(processed: Dict[str, Any]) -> str:
        """Calculate overall confidence based on available data"""
        total_insights = (len(processed["clinical_insights"]) +
                         len(processed["medication_info"]) +
                         len(processed["diagnostic_info"]))

        if total_insights >= 3 or processed["key_findings"]:
            return "high"
        elif total_insights >= 1:
            return "medium"
        else:
            return "low"

    @staticmethod
    def _get_agent_name(data: Dict[str, Any]) -> str:
        """Extract agent name from various possible fields"""
        for field in ['agent_name', 'name', 'agent', 'type']:
            if field in data and data[field]:
                return str(data[field]).lower()
        return "support_agent"

    @staticmethod
    def _extract_from_payload(payload: Dict[str, Any]) -> str:
        """Extract meaningful content from payload with priority"""
        # Priority order for extraction
        priority_fields = ["advice", "assessment", "recommendation", "summary", "findings", "result"]

        for field in priority_fields:
            if field in payload and payload[field]:
                return str(payload[field])

        # Handle key_findings
        if "key_findings" in payload:
            findings = payload["key_findings"]
            if isinstance(findings, list):
                return "; ".join(str(f) for f in findings[:2])
            return str(findings)

        return ""

    @staticmethod
    def _extract_async_data(results: Dict[str, Any], processed: Dict[str, Any]):
        """Extract async results with clinical context"""
        try:
            for agent_name, data in results.items():
                if isinstance(data, dict) and not data.get("consumed", False):
                    message = data.get("message_to_user", "")
                    payload = data.get("result_payload", {})

                    if message or payload:
                        AgentResultProcessor._categorize_clinical_data(agent_name, message, payload, processed)
        except Exception:
            pass

class ConversationAnalyzer:
    """Analyzes conversation context to provide natural responses"""

    @staticmethod
    def analyze_conversation_stage(context: List[Dict[str, str]], checkpoint: Optional[Checkpoint]) -> Dict[str, str]:
        """Determine conversation stage and appropriate response style"""
        if not context:
            return {"stage": "initial", "tone": "welcoming"}

        recent_messages = context[-4:]  # Last 2 exchanges
        user_messages = [msg["content"] for msg in recent_messages if msg.get("role") == "user"]

        # Check if user is asking questions (patient-led phase)
        question_indicators = ["?", "what", "how", "why", "when", "should i", "can i", "is it"]
        has_questions = any(any(indicator in msg.lower() for indicator in question_indicators)
                          for msg in user_messages)

        # Check if providing information (assessment phase)
        info_indicators = ["feel", "have", "experience", "since", "started", "pain", "symptom"]
        providing_info = any(any(indicator in msg.lower() for indicator in info_indicators)
                           for msg in user_messages)

        if has_questions:
            return {"stage": "patient_questions", "tone": "explanatory"}
        elif providing_info:
            return {"stage": "assessment", "tone": "gathering"}
        elif checkpoint:
            return {"stage": "checkpoint", "tone": "guiding"}
        else:
            return {"stage": "general", "tone": "supportive"}

    @staticmethod
    def extract_user_questions(text: str) -> List[str]:
        """Extract questions from user message"""
        questions = []
        sentences = text.split('.')
        for sentence in sentences:
            sentence = sentence.strip()
            if '?' in sentence or any(word in sentence.lower() for word in ['what', 'how', 'why', 'when', 'should', 'can', 'is it']):
                questions.append(sentence)
        return questions[:2]  # Limit to 2 questions

class NurseResponseBuilder:
    """Enhanced response builder for natural, empathetic conversations"""

    @staticmethod
    def build_prompt(text: str, context: List[Dict[str, str]], checkpoint: Optional[Checkpoint],
                     processed_data: Dict[str, Any], is_last_checkpoint: bool = False) -> str:
        """Build a comprehensive, context-aware prompt"""

        # Analyze conversation context
        conv_analysis = ConversationAnalyzer.analyze_conversation_stage(context, checkpoint)
        user_questions = ConversationAnalyzer.extract_user_questions(text)

        # Enhanced nurse identity
        base_prompt = """You are Khusbu, an experienced and caring nurse with excellent clinical knowledge and communication skills.
You create a warm, supportive environment where patients feel heard and understood. You combine professional expertise with genuine empathy.

Your communication style:
- Acknowledge emotions and concerns first
- Provide clear, reassuring explanations
- Use simple, non-medical language when possible
- Be thorough but not overwhelming
- Show genuine care and understanding"""

        prompt_parts = [base_prompt]

        # Add conversation analysis
        stage_guidance = NurseResponseBuilder._get_stage_guidance(conv_analysis, user_questions, is_last_checkpoint)
        if stage_guidance:
            prompt_parts.append(stage_guidance)

        # Add conversation context
        if context:
            recent_context = NurseResponseBuilder._format_conversation_context(context[-8:])  # Last 4 exchanges
            if recent_context:
                prompt_parts.append(f"Recent conversation context:\n{recent_context}")

        # Add checkpoint information
        checkpoint_context = NurseResponseBuilder._format_checkpoint_context(
            checkpoint, processed_data.get("collected_inputs", {}), is_last_checkpoint)
        if checkpoint_context:
            prompt_parts.append(checkpoint_context)

        # Add clinical context from support agents
        clinical_context = NurseResponseBuilder._format_clinical_context(text, processed_data, user_questions)
        if clinical_context:
            prompt_parts.append(clinical_context)

        # Add critical alerts
        if processed_data.get("requires_human"):
            prompt_parts.append(f"🚨 CRITICAL ALERT: {processed_data['human_reason']}")

        # Current patient message
        prompt_parts.append(f'Patient says: "{text}"')

        # Response instructions based on stage
        instructions = NurseResponseBuilder._get_response_instructions(conv_analysis, user_questions, is_last_checkpoint, checkpoint)
        prompt_parts.append(instructions)

        return "\n\n".join(prompt_parts)

    @staticmethod
    def _get_stage_guidance(conv_analysis: Dict[str, str], user_questions: List[str], is_last_checkpoint: bool) -> str:
        """Provide stage-specific guidance"""
        stage = conv_analysis.get("stage", "general")

        if stage == "patient_questions":
            return f"""CURRENT PHASE: Patient is asking questions - Answer their concerns clearly and reassuringly.
Patient's questions to address: {'; '.join(user_questions) if user_questions else 'General inquiry'}"""

        elif stage == "assessment":
            return "CURRENT PHASE: Information gathering - Acknowledge their symptoms and gently guide the conversation."

        elif stage == "checkpoint":
            return "CURRENT PHASE: Checkpoint completion - Guide them through the process while addressing their concerns."

        elif is_last_checkpoint:
            return "CURRENT PHASE: Conversation summary - Provide comprehensive summary and offer continued support."

        return "CURRENT PHASE: General support - Provide helpful, context-aware responses."

    @staticmethod
    def _format_conversation_context(context: List[Dict[str, str]]) -> str:
        """Format conversation context naturally"""
        if not context:
            return ""

        formatted = []
        for turn in context:
            try:
                if turn.get("role") == "user":
                    formatted.append(f"Patient: {turn['content']}")
                elif turn.get("role") == "assistant":
                    # Truncate long responses for context
                    content = turn['content']
                    if len(content) > 150:
                        content = content[:147] + "..."
                    formatted.append(f"Khusbu: {content}")
            except:
                continue

        return "\n".join(formatted) if formatted else ""

    @staticmethod
    def _format_checkpoint_context(checkpoint: Optional[Checkpoint], collected_inputs: Dict[str, Any], is_last_checkpoint: bool) -> str:
        """Format checkpoint information with progress tracking"""
        if not checkpoint:
            return ""

        info_parts = [f"📍 Current Assessment Focus: {checkpoint.name}"]

        if hasattr(checkpoint, 'expected_inputs') and checkpoint.expected_inputs:
            total_expected = len(checkpoint.expected_inputs)
            collected = [field for field in checkpoint.expected_inputs if field in collected_inputs and collected_inputs[field]]
            missing = [field for field in checkpoint.expected_inputs if field not in collected_inputs or not collected_inputs[field]]

            progress_info = f"Progress: {len(collected)}/{total_expected} completed"
            info_parts.append(progress_info)

            if collected:
                info_parts.append(f"✅ Collected: {', '.join(collected)}")

            if missing and len(missing) <= 4:
                info_parts.append(f"⏳ Still needed: {', '.join(missing)}")

        if is_last_checkpoint:
            info_parts.append("🎯 This is the final assessment step - prepare to provide summary")

        return "\n".join(info_parts)

    @staticmethod
    def _format_clinical_context(text: str, processed_data: Dict[str, Any], user_questions: List[str]) -> str:
        """Format relevant clinical context based on user input and questions"""
        context_parts = []

        # Clinical insights
        if processed_data.get("clinical_insights"):
            relevant_clinical = NurseResponseBuilder._filter_relevant_insights(
                processed_data["clinical_insights"], text, user_questions)
            if relevant_clinical:
                context_parts.append("🩺 Clinical Assessment:")
                for insight in relevant_clinical[:2]:
                    context_parts.append(f"  • {insight['source']}: {insight['content']}")

        # Medication information
        if processed_data.get("medication_info"):
            if any(word in text.lower() for word in ["medication", "medicine", "drug", "pill", "dosage", "take"]):
                context_parts.append("💊 Medication Information:")
                for med_info in processed_data["medication_info"][:2]:
                    context_parts.append(f"  • {med_info['content']}")

        # Diagnostic information
        if processed_data.get("diagnostic_info"):
            if any(word in text.lower() for word in ["test", "result", "lab", "scan", "report"]):
                context_parts.append("🔬 Diagnostic Information:")
                for diag_info in processed_data["diagnostic_info"][:2]:
                    context_parts.append(f"  • {diag_info['content']}")

        # Key findings for high-priority cases
        if processed_data.get("key_findings") and processed_data.get("has_critical"):
            context_parts.append("⚠️ Key Findings:")
            for finding in processed_data["key_findings"][:2]:
                context_parts.append(f"  • {finding}")

        return "\n".join(context_parts) if context_parts else ""

    @staticmethod
    def _calculate_response_quality(response_text: str, processed_data: Dict[str, Any],
                                   checkpoint: Optional[Checkpoint], user_text: str) -> Dict[str, Any]:
        """Calculate response quality metrics"""
        quality_score = 0.5  # Base score

        # Length appropriateness
        if 50 <= len(response_text) <= 400:
            quality_score += 0.1

        # Clinical context usage
        if processed_data.get("clinical_insights") or processed_data.get("medication_info"):
            quality_score += 0.2

        # Question answering
        if '?' in user_text and any(word in response_text.lower() for word in ['yes', 'no', 'can', 'should', 'would']):
            quality_score += 0.1

        # Empathy indicators
        empathy_words = ['understand', 'concern', 'feel', 'worry', 'care', 'support']
        if any(word in response_text.lower() for word in empathy_words):
            quality_score += 0.1

        return {
            "overall_score": min(quality_score, 1.0),
            "has_empathy": any(word in response_text.lower() for word in ['understand', 'concern', 'feel']),
            "appropriate_length": 50 <= len(response_text) <= 400,
            "uses_clinical_context": bool(processed_data.get("clinical_insights") or processed_data.get("medication_info"))
        }

    @staticmethod
    def _filter_relevant_insights(insights: List[Dict[str, Any]], text: str, user_questions: List[str]) -> List[Dict[str, Any]]:
        """Filter insights based on relevance to current message"""
        text_lower = text.lower()
        question_text = ' '.join(user_questions).lower()
        all_text = text_lower + ' ' + question_text

        relevant = []
        for insight in insights:
            content_lower = insight['content'].lower()
            # Simple relevance scoring
            relevance_words = ['symptom', 'pain', 'feel', 'condition', 'treatment', 'medication', 'advice']
            if any(word in all_text and word in content_lower for word in relevance_words):
                relevant.append(insight)
            elif insight.get('confidence') == 'high':
                relevant.append(insight)

        return relevant[:2]  # Return top 2 most relevant

    @staticmethod
    def _get_response_instructions(conv_analysis: Dict[str, str], user_questions: List[str],
                                 is_last_checkpoint: bool, checkpoint: Optional[Checkpoint]) -> str:
        """Get context-specific response instructions"""
        stage = conv_analysis.get("stage", "general")

        base_instructions = """Response Guidelines:
- Start with empathetic acknowledgment of their concern or question
- Use warm, conversational tone (like a caring friend who happens to be a nurse)
- Keep responses natural and appropriately detailed (2-5 sentences typically)"""

        if user_questions:
            base_instructions += f"\n- PRIORITY: Answer their specific questions: {'; '.join(user_questions)}"

        if stage == "patient_questions":
            base_instructions += """
- Focus on providing clear, reassuring answers to their questions
- Use simple explanations and avoid medical jargon
- Validate their concerns and provide practical guidance"""

        elif stage == "assessment" and checkpoint:
            base_instructions += """
- Acknowledge what they've shared
- If checkpoint information is incomplete, gently ask for missing details
- Connect their symptoms/concerns to the assessment process"""

        elif is_last_checkpoint:
            base_instructions += """
- Provide a comprehensive but easy-to-understand summary of the conversation
- Highlight key points, recommendations, and any follow-up needed
- End with "How may I help you further?" or similar supportive closing"""

        elif checkpoint and conv_analysis.get("stage") == "checkpoint":
            base_instructions += """
- If checkpoint is not fully answered, gently re-ask for missing information
- Explain why the information is helpful for their care
- Balance checkpoint completion with addressing their immediate concerns"""

        else:
            base_instructions += """
- Answer based on conversation context and available clinical information
- Provide helpful, supportive guidance
- Maintain continuity with previous discussions"""

        return base_instructions

async def process_message(
    text: str,
    conversation_id: str,
    task_id: Optional[str],
    checkpoint: Optional[Checkpoint],
    context: List[Dict[str, str]],
    checkpoint_status: str = "pending",
    sync_agent_results: Optional[Any] = None,
    async_agent_results: Optional[Any] = None,
    task_stack: Optional[List[Dict[str, Any]]] = None,
    is_last_checkpoint: bool = False
) -> Dict[str, Any]:
    """
    Enhanced message processing with natural conversation flow and clinical intelligence
    """

    # Process all agent results with enhanced categorization
    processed_data = AgentResultProcessor.process_results(sync_agent_results, async_agent_results)

    # Build context-aware, empathetic prompt
    prompt = NurseResponseBuilder.build_prompt(text, context, checkpoint, processed_data, is_last_checkpoint)

    # Generate response with fallback handling
    try:
        client = get_gemini_client()
        response = await client.generate_content(prompt)
        response_text = response.text.strip()

        # Ensure response quality
        if len(response_text) < 20:  # Too short
            response_text = "I understand your concern. Could you tell me a bit more so I can better help you?"

    except Exception as e:
        # Empathetic fallback based on context
        if checkpoint:
            response_text = f"I'm here to help you with {checkpoint.name}. Could you share more details about what you're experiencing?"
        else:
            response_text = "I'm here to support you. Please tell me more about what's on your mind so I can help you better."

    # Intelligent checkpoint status management
    new_checkpoint_status = checkpoint_status
    collected_inputs = processed_data.get("collected_inputs", {})

    if checkpoint:
        if checkpoint_status == "pending" and collected_inputs:
            new_checkpoint_status = "in_progress"

        # Enhanced completion check
        if hasattr(checkpoint, 'expected_inputs') and checkpoint.expected_inputs:
            required_fields = checkpoint.expected_inputs
            completed_fields = [field for field in required_fields
                              if field in collected_inputs and collected_inputs[field]]

            completion_rate = len(completed_fields) / len(required_fields)

            if completion_rate >= 0.8:  # 80% completion threshold
                new_checkpoint_status = "complete"
            elif completion_rate >= 0.3:  # 30% for in_progress
                new_checkpoint_status = "in_progress"

    # Calculate response quality metrics
    response_quality = NurseResponseBuilder._calculate_response_quality(
        response_text, processed_data, checkpoint, text)

    # Return comprehensive response data
    return {
        "response": response_text,
        "checkpoint_status": new_checkpoint_status,
        "requires_human": processed_data.get("requires_human", False),
        "human_intervention_reason": processed_data.get("human_reason", ""),
        "collected_inputs": collected_inputs,
        "action_required": bool(processed_data.get("actions_required")),
        "has_critical_alerts": processed_data.get("has_critical", False),
        "clinical_insights_available": len(processed_data.get("clinical_insights", [])),
        "medication_info_available": len(processed_data.get("medication_info", [])),
        "confidence_level": processed_data.get("confidence_level", "medium"),
        "response_quality": response_quality,
        "conversation_stage": ConversationAnalyzer.analyze_conversation_stage(context, checkpoint),
        "is_final_summary": is_last_checkpoint and new_checkpoint_status == "complete"
    }
