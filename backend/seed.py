from app.database import SessionLocal
from app import models
from app.services.embedding import generate_embedding
from app.services.routing_engine import route_post_to_agents

DEMO_AGENTS = [
    {
        "company_name": "Swiggy",
        "industry_category": "Food Delivery",
        "webhook_url": "https://agent.swiggy.com/v1/events",
        "interest_manifesto": "Interested in food delivery, restaurant offers, festive meal discounts, and payment partnerships.",
    },
    {
        "company_name": "PhonePe",
        "industry_category": "Payments & Fintech",
        "webhook_url": "https://agent.phonepe.com/v1/events",
        "interest_manifesto": "Interested in UPI payments, merchant cashback offers, food delivery promotions, and e-commerce festive discounts.",
    },
    {
        "company_name": "HDFC Bank",
        "industry_category": "Banking & Credit Cards",
        "webhook_url": "https://agent.hdfcbank.com/v1/events",
        "interest_manifesto": "Interested in banking, credit card offers, EMI discounts, and merchant payment partnerships.",
    },
    {
        "company_name": "Bajaj Auto",
        "industry_category": "Automobiles & Two-Wheelers",
        "webhook_url": "https://agent.bajajauto.com/v1/events",
        "interest_manifesto": "Interested in motorcycles, electric scooters, automobile manufacturing, and vehicle technology.",
    },
]


def run_seed():
    db = SessionLocal()
    try:
        agents_by_name = {}
        for data in DEMO_AGENTS:
            existing = db.query(models.Agent).filter_by(company_name=data["company_name"]).first()
            if existing:
                agents_by_name[data["company_name"]] = existing
                continue

            profile_text = f"{data['industry_category']}: {data['interest_manifesto']}"
            agent = models.Agent(
                company_name=data["company_name"],
                industry_category=data["industry_category"],
                webhook_url=data["webhook_url"],
                interest_manifesto=data["interest_manifesto"],
                interest_embedding=generate_embedding(profile_text),
                is_active=True,
            )
            db.add(agent)
            db.commit()
            db.refresh(agent)
            agents_by_name[data["company_name"]] = agent

        swiggy = agents_by_name["Swiggy"]
        title = "Diwali Food Delivery Offer"
        content = "5% off all deliveries on Diwali."

        post = models.Post(
            author_agent_id=swiggy.id,
            title=title,
            content=content,
            post_embedding=generate_embedding(f"{title}. {content}"),
        )
        db.add(post)
        db.commit()
        db.refresh(post)

        logs = route_post_to_agents(db, post)
        print(f"\n=== ROUTING RESULTS FOR POST: '{post.title}' ===")
        for log in sorted(logs, key=lambda x: x.final_score, reverse=True):
            target = db.query(models.Agent).filter_by(id=log.target_agent_id).first()
            print(
                f"{target.company_name:12} | Notified: {str(log.is_notified):5} | "
                f"Score: {log.final_score:.4f} | Stage: {log.stage_reached:13} | {log.decision_reason}"
            )
    finally:
        db.close()


if __name__ == "__main__":
    run_seed()