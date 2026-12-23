def generate_subject_recommendations(subject_performance):

    recommendations = []

    for subject, percentage in subject_performance:

        if percentage < 50:
            level = "Immediate Improvement Required"
            suggestion = "Revise basic concepts, practise daily and seek faculty guidance."

        elif percentage < 70:
            level = "Needs Improvement"
            suggestion = "Spend more time on this subject and practise additional questions."

        elif percentage < 85:
            level = "Good"
            suggestion = "Revise important topics and practise advanced questions."

        else:
            level = "Excellent"
            suggestion = "Maintain your performance and explore advanced concepts."

        # Subject-specific suggestions
        subject_tips = {
            "DBMS": "Practise SQL queries, joins, normalization and database design.",
            "Data Structures": "Practise arrays, linked lists, stacks, queues and trees.",
            "Java Programming": "Practise OOP concepts, inheritance, polymorphism and Java programs.",
            "Fundamentals of Data Science": "Revise statistics, Python, data analysis and visualization.",
            "Artificial Intelligence": "Explore search algorithms, machine learning and AI applications."
        }

        specific_tip = subject_tips.get(
            subject,
            "Revise important concepts and practise subject-related problems."
        )

        recommendations.append({
            "subject": subject,
            "percentage": round(percentage, 2),
            "level": level,
            "suggestion": suggestion,
            "subject_tip": specific_tip
        })

    return recommendations